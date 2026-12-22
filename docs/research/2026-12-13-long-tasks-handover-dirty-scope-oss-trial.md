# 2026-12-13：长任务子代理回执校验的 `.git` 指针文件、空跑基线与声明外脏改动实测

**结论**：`docs/decisions/long-tasks.md` 原版 `verify_handover_receipt` 只核对产物在仓内且非空、未核对 `git status` 实际改动范围与 `.git` 元数据，导致在 linked `git worktree` 中申报 `.git`（worktree 下的 `.git` 本身为非空文本文件）、空跑交回未改动基线文件、以及修改声明外文件／遗留未跟踪临时文件时全部静默返回 `0`。在 `fastify/fast-uri@e1f3ccc` 与 `eemeli/yaml@528ef30` 两座公开开源仓的 12 组对照中，旧版仅过 **5/12**，补齐 `git status --porcelain=v1 -z --untracked-files=all` 范围校验与 `.git` 拦截后 **12/12** 全部通过。
**证据归类**：他仓实做（本仓作者在本地公开开源仓独立 linked worktree 复跑，2 座开源仓）；他仓采用 **0**；独立盲评 **未评**。

## 测试入口与环境

- **实际读者入口**：[`docs/decisions/long-tasks.md`](../decisions/long-tasks.md)（L136–260，`verify_handover_receipt` 子代理交接回执校验脚本）。
- **本地环境**：Windows 原生环境，Python `3.13.5`，Git `2.56.0.windows.1`。
- **任务 1（linked worktree + Windows 反斜杠路径）**：[`fastify/fast-uri`](https://github.com/fastify/fast-uri) `@e1f3ccc`（独立临时 linked worktree，回执置于 worktree 内，测试后强制清理 worktree 保持原仓干净）。
- **任务 2（非 ASCII worktree + 仓外回执 `--repo` 边界）**：[`eemeli/yaml`](https://github.com/eemeli/yaml) `@528ef30`（非 ASCII 路径 `wt-校验-yaml`，回执存于 worktree 外经 `--repo` 指向目标 worktree）。

## 失败路径与修改前后对照（12 组实测）

| 场景 | 仓库 | 预期退出码 | 修改前（旧指引） | 修改后（新版校验） |
|---|---|---|---|---|
| 正常修改跟踪文件 + 仓内回执 | `fastify/fast-uri@e1f3ccc` | `0` | 通过：`0` | 通过：`0` |
| 正常新增未跟踪文件（Windows `\\` 路径） | `fastify/fast-uri@e1f3ccc` | `0` | 通过：`0` | 通过：`0` |
| 申报 linked worktree 的 `.git` 指针文件 | `fastify/fast-uri@e1f3ccc` | `5` | 失败：`0`（误放行） | 通过：`5`（拦截 `.git` 元数据） |
| 空跑申报未改动基线 `package.json` | `fastify/fast-uri@e1f3ccc` | `6` | 失败：`0`（误放行） | 通过：`6`（拦截无改动基线） |
| 声明 `README.md` 但暗改 `package.json` | `fastify/fast-uri@e1f3ccc` | `7` | 失败：`0`（误放行） | 通过：`7`（拦截声明外脏改动） |
| 声明 `README.md` 但遗留 `stray_debug.tmp` | `fastify/fast-uri@e1f3ccc` | `7` | 失败：`0`（误放行） | 通过：`7`（拦截声明外未跟踪文件） |
| 过期 `base_tree`（回归） | `fastify/fast-uri@e1f3ccc` | `3` | 通过：`3` | 通过：`3` |
| 非 ASCII worktree + 仓外回执 `--repo` | `eemeli/yaml@528ef30` | `0` | 通过：`0` | 通过：`0` |
| 申报 linked worktree 的 `.git` 指针文件 | `eemeli/yaml@528ef30` | `5` | 失败：`0`（误放行） | 通过：`5`（拦截 `.git` 元数据） |
| 空跑申报未改动基线 `package.json` | `eemeli/yaml@528ef30` | `6` | 失败：`0`（误放行） | 通过：`6`（拦截无改动基线） |
| 声明 `README.md` 但暗改 `package.json` | `eemeli/yaml@528ef30` | `7` | 失败：`0`（误放行） | 通过：`7`（拦截声明外脏改动） |
| 已提交交接显式加 `--allow-unchanged` | `eemeli/yaml@528ef30` | `0` | 通过：`0` | 通过：`0` |

## 写回改动与未验证边界

- **写回实际读者入口**：已更新 [`docs/decisions/long-tasks.md`](../decisions/long-tasks.md)，新增 `_parse_porcelain_z` 解析 `git status --porcelain=v1 -z --untracked-files=all`，自动豁免位于仓内的回执文件本身，规范化 Windows 路径，拦截 `.git` 元数据（退出 `5`）、未改动基线文件（退出 `6`，已提交交接可用 `--allow-unchanged` 放行）与声明外脏改动（退出 `7`，显式允许时用 `--allow-extra-dirty`）。
- **未验证边界**：
  - `.gitignore` 忽略的构建缓存或临时文件不会出现在 `git status --porcelain` 中，不被退出码 `7` 拦截。
  - 若子代理修改文件后又将内容改回与 `HEAD` 完全一致，脚本按无未提交改动返回 `6`（符合预期）；若工作区含子模块（submodule）脏状态，尚未单独验证。
  - 不代替 `git merge-tree` 语义合流与目标项目自身测试；他仓采用 `0`，独立盲评 `未评`。
