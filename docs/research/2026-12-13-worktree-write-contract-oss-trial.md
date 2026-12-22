# 多 Agent Worktree 写边界契约与三路干跑合并门禁：两座公开仓前后对照实测（2026-12-13）

**结论**：原版 `experiments/worktree-write-contract/check_worktree_contract.py` 仅在 4 文件合成样板仓通过自测，放进两座真实公开仓（`pallets/click` 与 `pallets/itsdangerous`）跑 8 组多 Worktree 并行场景时仅过 **2/8**（主干前进一步即因 `base..branch` 两点 diff 误报 `OUT_OF_BOUNDS_WRITE`、含 `lock` 子串的普通源码如 `block_utils.py` 误报 `SHARED_HOTSPOT_CONTESTED`、非 ASCII 路径因缺 `core.quotepath=false` 误报越界、Windows UTF-8 BOM 契约直接抛未捕获 `JSONDecodeError` 堆栈，且 worktree 切错分支漏检）。修复 5 处根因并补齐 4 条回归自测（19/19）后，两座公开仓 **8/8 全部通过**，畸形 JSON 亦干净退出 `2`。

**证据分层与限制**：本记录属于**外部公开仓实做**（两座浅克隆公开上游仓库临时目录实跑）＋ **19/19 样板自测**；**他仓采用 = 0**；独立盲评 = **未评（UNREVIEWED）**；**在线多 Agent 真实耗时加速比未验证**。

## 1. 实际读者入口与实验条件

- **读者入口**：[08 · 多 Agent 与并行](../08-multi-agent.md#何时可并行-worktree-vs-何时必串行2026-12-写契约门槛) 与 [Worktree 写边界门禁 README](../../experiments/worktree-write-contract/README.md)。
- **测试环境**：原生 Windows，Python `3.13.5`，`git version 2.56.0.windows.1`。
- **目标公开仓（浅克隆 `--depth 1`，每仓创建 2 个真实 linked `git worktree` 并提交真实改动）**：
  - **任务一（主验证）**：[`pallets/click`](https://github.com/pallets/click) @ `656c391b60c93f2cb052967f7e9c66a8d678900d`
  - **任务二（跨仓边界）**：[`pallets/itsdangerous`](https://github.com/pallets/itsdangerous) @ `672971d66a2ef9f85151e53283113f33d642dabd`

## 2. 修改前后 8 组两仓实测对照

修改前总耗时 **15.485 s**（**2/8** 通过）；修改后总耗时 **18.004 s**（**8/8** 通过，另测畸形 JSON 干净返回 `2` 无堆栈，耗时 `93.78 ms`）。

| # | 目标公开仓 | 真实跨模块并行场景 | 期望退出码 / 规则码 | 修改前（结果 / 耗时 / 失败路径） | 修改后（结果 / 耗时） |
|---|---|---|---|---|---|
| 1 | `pallets/click` | 双 worktree 互不相交改动（`formatting.py` vs `docs/r211_note.md`） | `0` / `[]` | ✅ `0` / `778.90 ms` | ✅ `0` / `1085.77 ms` |
| 2 | `pallets/click` | 并行期间主干 `main` 前进 1 提交（改 `README.md`），worktree 未碰 | `0` / `[]` | ❌ `1` / `805.67 ms`（误报 `OUT_OF_BOUNDS_WRITE`） | ✅ `0` / `995.15 ms` |
| 3 | `pallets/click` | 任务写含 `lock` 子串的普通源码 `src/click/block_utils.py` | `0` / `[]` | ❌ `1` / `196.58 ms`（误报 `SHARED_HOTSPOT_CONTESTED`） | ✅ `0` / `200.47 ms` |
| 4 | `pallets/click` | worktree 在 `docs/**` 下新增非 ASCII 文件 `docs/中文说明.md` | `0` / `[]` | ❌ `1` / `750.65 ms`（八进制转义致误报 `OUT_OF_BOUNDS_WRITE`） | ✅ `0` / `1002.70 ms` |
| 5 | `pallets/click` | Windows PowerShell 带 UTF-8 BOM 写出契约 JSON | `0` / `[]` | ❌ `1` / `85.77 ms`（未捕获 `JSONDecodeError` Traceback） | ✅ `0` / `213.57 ms` |
| 6 | `pallets/itsdangerous` | 第二公开仓组合：主干前进 + 非 ASCII 文档 + UTF-8 BOM 契约 | `0` / `[]` | ❌ `1` / `95.21 ms`（未捕获 `JSONDecodeError` Traceback） | ✅ `0` / `1007.21 ms` |
| 7 | `pallets/itsdangerous` | 第二公开仓：worktree 切到错误分支 `agent/wrong-branch` | `1` / `WORKTREE_BRANCH_MISMATCH` | ❌ 漏检分支失配（仅因 bug #2 误报 `OUT_OF_BOUNDS_WRITE`） | ✅ `1` / `972.38 ms`（精准报 `WORKTREE_BRANCH_MISMATCH`） |
| 8 | `pallets/itsdangerous` | 第二公开仓负例：无主热点 `pyproject.toml` + 越界修改 `signer.py` | `1` / `SHARED_HOTSPOT_CONTESTED`, `OUT_OF_BOUNDS_WRITE` | ✅ `1` / `808.85 ms` | ✅ `1` / `1021.45 ms` |

## 3. 修复的 5 处根因

1. **三点分叉 diff + 真实共同祖先三路合并**：将 `git diff --name-only base_ref..branch` 改为 `git -c core.quotepath=false diff --name-only base_ref...branch`，并将 `git merge-tree --write-tree` 改为直接基于两分支真实共同祖先执行，消除主干前进引发的 `OUT_OF_BOUNDS_WRITE` 误报。
2. **路径段/扩展名级热点正则**：用 `HOTSPOT_PATH_RES`（`migrations/`、`*.lock`、`package-lock.json`/`pnpm-lock.yaml`、`schema.*`、`routes.*`）替代粗粒度子串 `"lock"`/`"schema"`/`"routes"`，消除对 `block_*`、`clock_*`、`unlock_*` 等普通源码的误杀。
3. **非 ASCII 路径透传**：为 `git ls-files` 与 `git diff --name-only` 统一添加 `-c core.quotepath=false`。
4. **Worktree 实际分支校验（`WORKTREE_BRANCH_MISMATCH`）**：在 `verify_worktrees()` 中先校验 `git rev-parse --abbrev-ref HEAD` 与契约声明 `branch` 一致，防止代理切错分支或 detached HEAD 时被旧分支引用掩盖。
5. **Windows UTF-8 BOM 与畸形 JSON 干净退出**：入口改为 `encoding="utf-8-sig"` 并捕获 `OSError`/`JSONDecodeError` 返回退出码 `2`（零 Traceback）。

## 4. 适用边界与未验证项

- **未验证（不外推）**：
  - 仍仅覆盖文件级写边界、热点归属、分支一致、编号迁移碰撞与文本三路合并；**不替代**合并态工作树中的类型检查、构建与集成测试（跨文件语义签名漂移须靠测试套件拦截）。
  - 3+ 路并行分支的传递性合并冲突（两两无冲突但三路合入后触发语义冲突）、浅克隆仓缺共同祖先导致 `merge-tree` 失败的自动补历史流程，以及真实多 Agent（Claude Code / Codex）并发写 worktree 的端到端耗时与成本加速比均标为**未验证**。
