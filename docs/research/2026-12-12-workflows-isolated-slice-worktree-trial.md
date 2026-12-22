# `07-workflows.md` 隔离工作树切片脚本（`run_isolated_slice.sh`）跨仓实测

> **结论**：原样提取 [docs/07-workflows.md](../07-workflows.md)（L327–352）的 `run_isolated_slice.sh` 在原生 Windows Git Bash（Git `2.56.0.windows.1`）跨 `pallets/click`（Python）与 `ai/nanoid`（JavaScript/Node.js）两座公开仓实测 5 个真实读者场景，旧版在两仓均 **`0/5`** 暴露结构性缺陷：① 在非 `main` 分支运行完两轮测试后于末行 `git diff --stat main...HEAD` 退出 `128`；② 从子目录运行把 `.worktrees/` 建进仓库内部污染主工作区（`?? .worktrees/`）；③ Agent 留下的未提交改动在 `main...HEAD` 中完全不可见；④ 基线测试失败后泄漏空 worktree 与孤儿分支导致同切片名重试退 `255`；⑤ 非法切片名（`../escape`）未前置校验。
> **修复**：已将 `git rev-parse --show-toplevel` 仓根锚定、`BASE_SHA` 绑定、已提交与未提交双差量输出、基线阶段失败自动回滚及切片名白名单校验写回 `docs/07-workflows.md`，两仓复验均 **`5/5`** 通过。
> **验证口径**：本记录属于**外部公开仓隔离副本实测**（零新增合成检查器）；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 环境与受测对象

- **日期与环境**：2026-12-12，原生 Windows，Git `2.56.0.windows.1`，Git Bash，Python `3.13.5`，Node.js `v22.23.2`。
- **实际读者入口**：[docs/07-workflows.md](../07-workflows.md)（`scripts/run_isolated_slice.sh`）。
- **两座跨生态外部公开仓**（独立浅克隆至系统临时目录，零污染本仓）：
  1. **主仓（Python）**：`pallets/click`（基线 `656c391b60`，仓根与子目录 `src/`）。
  2. **边界仓（JavaScript / Node）**：`ai/nanoid`（基线 `ca08cb09b1`，仓根与子目录 `test/`，真实 `node --test test/non-secure.test.js`）。

## 2. 修改前 vs 修改后 5 场景实测对照

| 场景 | `pallets/click` 修改前 | `pallets/click` 修改后 | `ai/nanoid` 修改前 | `ai/nanoid` 修改后 |
|---|---|---|---|---|
| **S1 非 `main` 分支（`dev-feature`）仓根执行** | 跑完两轮测试后 **`rc=128`**（`main...HEAD` 报错，`1.15s`） | **`rc=0`**（按 `BASE_SHA..HEAD` 输出，`2.34s`） | **`rc=128`**（`1.64s`） | **`rc=0`**（`2.72s`） |
| **S2 子目录执行（`src/` / `test/`）** | `rc=0`（`1.13s`），但主仓被污染 `?? .worktrees/` | `rc=0`（`2.23s`），主仓 `status` 为空（零污染） | `rc=0`（`1.75s`），主仓被污染 `?? .worktrees/` | `rc=0`（`2.74s`），主仓 `status` 为空（零污染） |
| **S3 Agent 产出未提交改动** | `rc=0`（`1.13s`），第 3 步输出 **`saw_edit=False`** | `rc=0`（`2.44s`），第 3 步明确列出 `README.md`（`saw_edit=True`） | `rc=0`（`1.78s`），**`saw_edit=False`** | `rc=0`（`2.97s`），**`saw_edit=True`** |
| **S4 基线测试失败后同名重试** | 首跑 `rc=1` 且**泄漏 worktree+分支**，重试退 **`255`** | 首跑 `rc=1` 自动回滚无泄漏，重试 **`rc=0`**（`2.19s`） | 首跑 `rc=1` 泄漏，重试退 **`255`** | 首跑 `rc=1` 自动回滚无泄漏，重试 **`rc=0`**（`2.83s`） |
| **S5 非法切片名（`../escape`）** | 透传给 `git worktree` 报 `rc=255` | 前置拒绝 **`rc=2`** 并给明确报错 | 透传报 `rc=255` | 前置拒绝 **`rc=2`** 并给明确报错 |

## 3. 适用边界与未验证项

- **安全前提**：`TEST_CMD` 与可选环境变量 `SLICE_AGENT_CMD` 经 `bash -c` 执行，仅限受信任开发者/CI 传入，切勿拼接不可信外部文本。
- **阶段回滚边界**：仅在 `[1/3] baseline` 阶段失败时自动删除刚建的空 worktree 与分支；一旦进入 `[2/3] agent` 或 `[3/3] verify`，即使验证失败也会保留 worktree 供人工排查与返工。
- **未验证项**：未在无头真实 LLM CLI（如 `codex exec` / `claude -p`）中端到端运行 `[2/3]`；未在 macOS/Linux 上复跑新版脚本；独立盲评后端额度冷却中（**未评**）；**他仓采用 = 0**。
