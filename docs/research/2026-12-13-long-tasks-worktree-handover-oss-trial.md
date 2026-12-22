# 长任务跨 Linked Worktree 子代理回执校验：两座公开仓前后对照实测（2026-12-13）

**结论**：直接照抄修改前的 `docs/decisions/long-tasks.md` 回执校验脚本，在真实公开仓 `pallets/click` 与 `pallets/itsdangerous` 上从主检出目录核验子代理 linked `git worktree` 回执时，10 组场景仅过 **3/10**（主检出目录核验 worktree 必因默认读取调用方 CWD 的 `HEAD^{tree}` 误拒、Windows PowerShell UTF-8 BOM 回执直接报 `JSONDecodeError`，且 `checks_passed: [false]`／`["   "]` 静默返回 `0` 误放行）。按实测将 Git 上下文绑定到回执所在目录（或显式 `--repo`）、改用 `utf-8-sig` 读入并强校验 `checks_passed` 元素为非空字符串后，两座公开仓 10/10 全部通过（外置回执加 `--repo` 亦通过）。

**证据分层与限制**：本记录属于**外部公开仓实做**（在两座浅克隆的真实上游仓库临时目录内运行）；**他仓采用 = 0**；独立盲评 = **未评（UNREVIEWED）**；不替代工作区脏文件检查、`git merge-tree` 干跑合并或目标项目测试套件。

## 1. 读者入口与实验条件

- **实际读者入口**：[长任务与交接决策](../decisions/long-tasks.md#子代理分派决策树与落盘回执完整性校验) 与 [08 · 多 Agent 与并行](../08-multi-agent.md#何时可并行-worktree-vs-何时必串行2026-12-写契约门槛)。
- **测试环境**：原生 Windows，Python `3.13.5`，`git version 2.56.0.windows.1`。
- **目标公开仓（浅克隆 `--depth 1`，创建真实 linked `git worktree` 与独立分支提交）**：
  - **任务一（主验证）**：[`pallets/click`](https://github.com/pallets/click) @ `656c391b60c93f2cb052967f7e9c66a8d678900d`
  - **任务二（跨仓边界）**：[`pallets/itsdangerous`](https://github.com/pallets/itsdangerous) @ `672971d66a2ef9f85151e53283113f33d642dabd`
- **执行方式**：分别从修改前后的 `docs/decisions/long-tasks.md` 原文直接提取 Python 代码块落盘执行，不做手工改写。

## 2. 修改前后 10 组真实跨 Worktree 对照结果

修改前总耗时 **14.639 s**（**3/10** 通过）；修改后总耗时 **12.734 s**（**10/10** 通过，另增外置回执 `--repo` 边界验证 **1/1** 通过，耗时 `318.44 ms`）。

| # | 目标公开仓 | 真实场景 | 期望退出码 | 修改前（结果 / 耗时 / 失败路径） | 修改后（结果 / 耗时） |
|---|---|---|---:|---|---|
| 1 | `pallets/click` | 子代理在 worktree 根目录内自验有效回执 | `0` | ✅ `0` / `266.60 ms` | ✅ `0` / `302.07 ms` |
| 2 | `pallets/click` | 主 Agent 从主检出目录核验 linked worktree 回执 | `0` | ❌ `3` / `255.15 ms`（误取主检出 `HEAD^{tree}`，报 `base_tree differs`） | ✅ `0` / `263.45 ms` |
| 3 | `pallets/click` | Windows PowerShell 带 UTF-8 BOM 写入回执 | `0` | ❌ `1` / `68.23 ms`（`Unexpected UTF-8 BOM`） | ✅ `0` / `300.04 ms` |
| 4 | `pallets/click` | 伪造通过项 `checks_passed: [false]` | `4` | ❌ `0` / `272.56 ms`（**静默误放行** `accepted: true`） | ✅ `4` / `69.84 ms` |
| 5 | `pallets/click` | 空白通过项 `checks_passed: ["   "]` | `4` | ❌ `0` / `295.87 ms`（**静默误放行** `accepted: true`） | ✅ `4` / `71.96 ms` |
| 6 | `pallets/click` | 主检出目录核验非 ASCII 路径 linked worktree（`*-工作树-wt`） | `0` | ❌ `3` / `272.53 ms`（误取主检出 `HEAD^{tree}`） | ✅ `0` / `309.32 ms` |
| 7 | `pallets/itsdangerous` | 第二公开仓：主检出目录核验 linked worktree 回执 | `0` | ❌ `3` / `261.74 ms`（误取主检出 `HEAD^{tree}`） | ✅ `0` / `292.27 ms` |
| 8 | `pallets/itsdangerous` | 第二公开仓：过期 `base_tree`（填成主分支旧树） | `3` | ✅ `3` / `296.80 ms` | ✅ `3` / `273.06 ms` |
| 9 | `pallets/itsdangerous` | 第二公开仓：`deliverables` 用 `../` 越界指向同级主检出文件 | `5` | ✅ `5` / `257.69 ms` | ✅ `5` / `285.05 ms` |
| 10 | `pallets/itsdangerous` | 第二公开仓：主检出目录核验非 ASCII worktree + UTF-8 BOM | `0` | ❌ `1` / `55.38 ms`（`Unexpected UTF-8 BOM`） | ✅ `0` / `310.58 ms` |

**附加边界验证（修改后）**：当回执 JSON 存放在仓库目录之外的独立状态目录时，通过 `verify_handover_receipt.py <external_receipt.json> --repo <worktree_dir>` 显式指定 `pallets/itsdangerous` 的 linked worktree，返回 `0`（`318.44 ms`）并正确解析该 worktree 内的产物路径。

## 3. 写回读者入口的 3 处最小有效改动

1. **绑定目标 worktree 而非调用方 CWD**：默认以 `receipt_path.resolve().parent`（或显式 `--repo`）作为 `git -C <dir> -c core.quotepath=false` 的工作目录，并指定 `encoding="utf-8"`，使主 Agent 留在主检出目录即可安全校验任意 linked worktree（含非 ASCII 路径）与独立状态目录回执。
2. **兼容 Windows UTF-8 BOM**：将 `encoding="utf-8"` 改为 `encoding="utf-8-sig"`，避免 PowerShell `Set-Content -Encoding UTF8`／`Out-File` 写出的回执在 `json.loads` 第一字节报错。
3. **封堵 `checks_passed` 列表假阳性**：仅接受 `checks_passed is True` 或**非空且全为非空字符串**的列表，拒绝 `[false]`、`[""]`、`["   "]`、`[null]`。

## 4. 适用边界与未验证项

- **未验证（不外推）**：
  - 本脚本只校验“回执格式＋目标 worktree `HEAD^{tree}`＋产物位于该 worktree 内且非空”，**不检查**未提交的脏工作区改动、跨 worktree 三路合并冲突或目标仓库单元测试结果（须与 `git status --porcelain`、`git merge-tree --write-tree` 及项目测试配合）。
  - 符号链接（symlink）跨目录指向仓外文件、Windows 长路径（`>260` 字符未启用 `LongPathsEnabled`）及 macOS／Linux 大小写敏感文件系统差异本轮**未验证**。
  - 在线多 Agent（Claude Code／Codex）端到端并发写 worktree 的真实耗时加速比与跨仓外部采用仍为**未验证 / 0 采用**。
