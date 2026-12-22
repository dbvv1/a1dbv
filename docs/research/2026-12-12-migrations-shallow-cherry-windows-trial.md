# 2026-12-12 实测：原生 Windows 浅仓分叉诊断与 `git cherry` 边界（`docs/decisions/migrations.md` L68–84）

- **结论**：原指引只要求 `git merge-base` 命中就跑 `rev-list`/`cherry`，在含合并提交的真实浅仓（`pallets/click`）上，`merge-base` 退出 `0` 后 `rev-list --left-right --count` 仍因另一条父链触及 `.git/shallow` 虚高 4.3 倍（真实 `6/0`，误报 `9/0`、`26/0`）；补加 `git log --format="%H %D" base...candidate` 核清 `grafted` 并显式加深双端 SHA 后，在 `pallets/click` 与 `psf/requests` 两座公开仓均精准还原真实分叉。
- **零新增合成检查器**：本轮直接按读者实际入口 `docs/decisions/migrations.md` L68–84 在两座公开开源仓前后对照实跑，未新增任何合成检查脚本，有效改法已写回该决策页。
- **验证分层与边界**：属**原生 Windows（Git `2.56.0.windows.1`）外部公开仓实测**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**（本地盲评后端额度冷却中）；未验证多远端子模块或超过 100 层的深合并图。

## 1. 环境与实际读者入口

- **实际读者入口**：`docs/decisions/migrations.md` §「接收旧迁移 PR：从当前主干接差量」（L68–84）
- **运行环境**：原生 Windows、Git `2.56.0.windows.1`、`core.autocrlf=true`、`core.symlinks=false`、PowerShell 5.1
- **真实公开仓库**（独立临时目录浅克隆，未污染本仓）：
  1. 主任务仓：`pallets/click`（BSD-3-Clause，含多层合并提交），`base = 656c391b60c93f2cb052967f7e9c66a8d678900d`，`candidate = 1ef22c0d2d94b7d52c0d17a80f09ee2e0a85e8f4`（20 层基线真值：`merge-base = 1ef22c0d2d`，`rev-list = 6\t0`）
  2. 边界复验仓：`psf/requests`（Apache-2.0，线性历史且含 `i/crlf` 批处理文件 `docs/make.bat`），`base = 76dfda3dbbe33933fa68700320ad889a3b97aa6a`，`candidate = 6af0b94158bbe10c45e754e85f9701f401e6aa9c`（20 层基线真值：`merge-base = 6af0b94158`，`rev-list = 5\t0`）

## 2. 主任务对照（`pallets/click`）：修改前失败路径、返工与耗时

| 步骤 | 执行命令与条件 | `merge-base` | `rev-list --left-right --count` | 区间 `grafted` 计数 | 耗时 | 读者决策后果 |
|---|---|---:|---:|---:|---:|---|
| 1. 修改前（双端 `--depth=1`） | 原 L70–76 | 退 `1`（空） | `1\t1`（假分叉） | 2 | 0.43s | `git cherry -v` 误将已是祖先的 `1ef22c0d2d` 标 `+` |
| 2. 返工尝试 A（无 refspec `--deepen=5`） | `git fetch --deepen=5 --no-tags origin` | 退 `0`（`1ef22c0d2d`） | — | — | 6.88s | 额外拉回无关远端分支（`origin/main`、`origin/parser-rewrite-1`），耗时约显式双端加深 2.7 倍 |
| 3. 修改前盲区（显式 `--deepen=3`） | `git fetch --deepen=3 --no-tags origin <base>` | **退 `0`（`1ef22c0d2d`）** | **`9\t0`（虚高）** | **3** | 2.68s | **核心反直觉陷阱**：`merge-base` 已通过，但合并提交另一父链仍被 `.git/shallow` 截断 |
| 4. 返工加剧（继续 `--deepen=5`） | `git fetch --deepen=5 --no-tags origin <base>` | **退 `0`（`1ef22c0d2d`）** | **`26\t0`（4.3x 虚高）** | **4** | 2.38s | 不查 `grafted` 会把真实 6 提交误判为 26 提交 |
| 5. 修改后达标（显式双端 `--deepen=12`） | `git fetch --deepen=12 --no-tags origin <base> <cand>` + 核 `grafted` | 退 `0`（`1ef22c0d2d`） | **`6\t0`（命中真值）** | **0** | 3.59s + 0.45s（PS5.1 核验） | 仍保持浅仓（`is-shallow=true`），但区间无 `grafted`，计数与 20 层真值完全一致 |

### `git cherry -v` 在 `pallets/click` 上的三类实测盲区

以 `4f776f287a` 为基线、真实 3 提交链 `4b302e62..e283178c` 及合并提交 `656c391b60` 复现：
1. **合并提交静默略过**：`git log --oneline 4f776f28..656c391b` 输出 **4** 行，`git cherry -v` 仅输出 **3** 行（合并提交 `656c391b` 完全不出现）。
2. **Squash 合并全报假 `+`**：将 3 个真实提交 `git merge --squash` 到 `base-squash` 后，`git cherry -v` 将 **3/3** 全部标 `+`（误判未合入），而 `git diff --quiet base-squash e283178c` 退出 **`0`**（净树差异为空）。
3. **Cherry-pick 后 Revert 仍报假 `-`**：在 `base-revert` 上 `cherry-pick 4b302e62` 再 `revert` 后，`git cherry -v` 仍将 `4b302e62` 标 `-`（误判已在主干），而 `git diff --stat` 显示 `8 files changed, 15 insertions(+), 151 deletions(-)`。

## 3. 第二座真实公开仓边界复验（`psf/requests`）

| 阶段 | 命令 | `merge-base` | `rev-list` | 区间 `grafted` | 耗时 | 结果 |
|---|---|---:|---:|---:|---:|---|
| 初始浅检出 | 双端 `--depth=1` | 退 `1` | `1\t1` | 2 | 4.45s + 4.87s | `cherry -v` 误将 `6af0b94158` 标 `+` |
| 修改后加深 #1 | `--deepen=3 --no-tags origin <base> <cand>` | 退 `1` | `4\t4` | 2 | 2.08s | `grafted=2` 立即拦截，拒绝采信 `4\t4` |
| 修改后加深 #2 | `--deepen=8 --no-tags origin <base> <cand>` | 退 `0`（`6af0b94158`） | **`5\t0`（命中真值）** | **0** | 2.35s | 精准匹配 20 层真值 `5\t0` |

### Windows 行尾边界（`psf/requests` 真实 `i/crlf` 文件 `docs/make.bat`）

- 在 `docs/make.bat` 末尾分别以 CRLF（`cand_crlf`）和 LF（`base_lf`）追加同一行 `REM trial line`：
  - `git cherry -v base_lf cand_crlf` 输出 **`-`**（因 `git patch-id` 忽略行尾空白而判为等价）。
  - `git diff --quiet base_lf cand_crlf` 退出 **`1`**（字节存在真实 CRLF/LF 差异），`git diff --ignore-cr-at-eol --quiet` 退出 **`0`**。
  - **操作启示**：对 `.bat`/`.cmd` 等行尾敏感文件，不能凭 `git cherry` 的 `-` 跳过 `git diff` 字节核对。

## 4. 适用边界与未验证项

- **适用**：在 CI 浅克隆、审查副本或跨平台（含原生 Windows PowerShell 5.1）接收旧迁移 PR、评估分叉与补丁等价的读者。
- **不适用 / 未验证**：
  - 历史深度极大、反复 `--deepen` 成本高于直接 `git fetch --unshallow` 时，应在审查副本直接 `--unshallow`。
  - 本轮仅验证 Git 历史与补丁区分命令，未在 `pallets/click` / `psf/requests` 上执行各自业务单测套件；独立盲评未评，他仓采用 = 0。
