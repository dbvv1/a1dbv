# PR 四层无损预检、浅仓 `--boundary` 截断拦截、全层 Setext 消歧与零暂存红绿复验五仓实测（2026-12-18）

**结论摘要**：
1. 跨五座真实外部开源仓（主验证 `bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51`、`sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03` 共 24 项，外加未参与规则设计的第二独立仓 `floating-ui/floating-ui@c3042f1` 复用 8 项）原样实跑本仓 6 个交付前自验入口，暴露出四簇会误放真实冲突、误杀合法文档标题、漏放浅仓历史截断或破坏开发者 `git stash` 的跨模块缺陷（改前基线 `0/32` 通过）。
2. 在根层统一修补 `docs/decisions/upstream-contributions.md`、`docs/decisions/migrations.md`、`docs/00-state-of-ai-coding.md`、`docs/24-community-workflows.md`、`docs/19-experiments.md` 与 `scripts/prepare_git_delivery.py`（含 `tests/test_prepare_git_delivery.py` 回归），并串联未修改的 `docs/07` `run_isolated_slice.sh`、`docs/06` `stop_verify.py`、`docs/09` `triage_diff.py`、`docs/21` `precheck_sliding_replay.py`／`verify_receipt.py` 及 `scripts/{validate_task,validate_relay,check_execution_snapshot,check_repo,check_public}.py`，32 项跨模块检查升至 `32/32` 全绿。
3. **证据分层与未验证边界**：本轮属本仓样本外五座真实开源仓离线工作树实测（`[研究：本仓库实测]`）；**外部开源仓库采用数 = 0**；本地 `agy` 与 `codex` 处于 429 配额冷却期，独立盲评标 **「未评」**；本机缺 `jq` 二进制（`jq` 分支标 **「未运行」**），浅克隆冻结对象套件 `test_absorption_batch` 与游戏域 POSIX 套件 `test_engine_test_runners` 未运行，在线多模型端到端 PR 评审净收益未在本轮重跑。

## 1. 实测复现的四簇跨模块读者路径缺陷

| 缺陷簇与受影响入口 | 真实外部仓复现输入 | 原样指南／脚本实测失败表现（`before`） | 根因与修复契约（`after`） |
|---|---|---|---|
| **C1. PR 无损预检吞掉冲突退出码且误杀 `.md`/`.rst` Setext 标题**<br>[`upstream-contributions.md`](../decisions/upstream-contributions.md) L56–118 | `bottle@4bf4816`、`svelte@10fdca7`、`xyflow@a50bf03`、`oil-ui@6abfc51` 含未跟踪 `<<<<<<< HEAD`、尾随空白或新增 7 字 `.rst`/`.md` Setext 一级标题 `=======` | Bash 段缺 `set -euo pipefail`，`diff --cached --check "$base"` 返回 `rc=2` 被后续 `merge-tree`（`rc=0`）覆盖成**假绿**；PowerShell 5.1 段遇 `.rst`/`.md` 合法 7 字 `=======` 标题直接报 `leftover conflict marker` 退出 `2` | Bash 包入 `( set -euo pipefail ... )` 子壳隔离变量与 `trap`；双端统一状态机仅在 `.md`/`.rst` 无真实 `<<<<<<<`/`|||||||`/`>>>>>>>` 标记时豁免 `^={7,}$` 行，保留尾随空白与真实冲突拦截（`rc=2`），真实 `.git/index` 字节零改动 |
| **C2. 单入口门禁与 5 分钟体检在已跟踪／暂存层误杀 Setext 标题 + 互斥指令文件重复累加**<br>[`00-state-of-ai-coding.md`](../00-state-of-ai-coding.md) L83–104、[`24-community-workflows.md`](../24-community-workflows.md) L457–492 | 修改已跟踪 `bottle/docs/routing.rst`、`svelte/packages/svelte/README.md` 追加 7 字 `=======` 标题；`xyflow` 根目录并存 `500 B` `AGENTS.override.md`、`28,000 B` `AGENTS.md` 与 `300 B` `CLAUDE.md` | `00` 末尾裸跑 `git diff --check`、`24` 裸跑 `diff --check` 与 `diff --cached --check`，全部在已跟踪／暂存 `.rst`/`.md` 上崩溃（`rc=2`）；`24` 将同目录被 `AGENTS.override.md` 遮蔽的 `28,000 B` `AGENTS.md` 一并相加报 `29,000 B` | `00` 与 `24` 对临时索引、已暂存与未暂存工作树统一走 `check_ws` 过滤；`24` 按宿主实际加载优先级分别输出 `CODEX_INSTRUCTION_BYTES`（`AGENTS.override.md > AGENTS.md > CLAUDE.md` 单层择一）与 `CLAUDE_INSTRUCTION_BYTES`（核 `@AGENTS.md` 导入或原生回退），`TOTAL_INSTRUCTION_BYTES` 取两者有效上限 |
| **C3. 浅仓旧迁移 PR 门禁漏放共同 `merge-base` 边界截断与无共同祖先孤立分支**<br>[`migrations.md`](../decisions/migrations.md) L74–102 | `bottle`、`xyflow`（含关联 `git worktree` 子目录）、`oil-ui`、`floating-ui` 浅克隆：共同基线 `G`（或其下方父提交 `P1`）落在 `.git/shallow`，候选分支合并了 `G` 之前已入主干的旧侧链 | `git rev-list base...candidate` 对称差集默认**排除共同 `merge-base` 节点 `G` 本身**，Bash 与 PS 5.1 交集均为空（`rc=0` 假绿），致 `rev-list --left-right --count` 将旧侧链虚算进 `base..candidate`（`1\t1` 虚高为 `1\t5`）；PS 5.1 未跑 `merge-base` 放行无共同祖先浅分支 | 双端先强制 `git merge-base --all base candidate` 非空且退出 `0`，再用 `--path-format=absolute --git-path shallow` 对齐 `merge-base --all` ∪ `rev-list --boundary base...candidate`（若区间触达 `--max-parents=0` 根提交则补核 `rev-list base candidate`），`--unshallow`/`--deepen` 后恢复 `0` 且不误伤健康浅分支 |
| **C4. `git stash` 红绿复验误弹开发者原有暂存栈 + `prepare_git_delivery.py` 漏拦联接点越界**<br>[`19-experiments.md`](../19-experiments.md) L109–113、[`prepare_git_delivery.py`](../../scripts/prepare_git_delivery.py) | `bottle`（无 `src/` 扁平布局）与 `oil-ui`（新增未跟踪模块 + 预置开发者 `stash@{0}`）跑 `19` §6 红绿命令；经 Windows NTFS Junction／符号链接调用 `prepare_git_delivery.py --repo` | `git stash push -- src` 在无 `src/` 仓报 `rc=1`、在纯新增未跟踪源码仓报 `No local changes`（`rc=0` 假绿且恒真测试亦退 `0`），随后 `; git stash pop` 无条件弹出并销毁开发者原有 `stash@{0}`；`prepare_git_delivery.py` 对 NTFS Junction 返回 `rc=0` | `19` §6 改为零暂存的临时 `git worktree add --detach "$bad_wt" HEAD`，仅拷入新测试确认基线必红（`bad_rc == 0` 退 `1` 拒收恒真测试，`126/127/49/9009` 退 `2`），再回当前树验全绿，兼容 `src/` 与扁平布局；`prepare_git_delivery.py` 补齐 `--repo` 与 `--show-toplevel` 祖先符号链接／NTFS Junction 校验（`rc=2`，`stdout` 为空） |

## 2. 五仓 32 项「原样指南 vs 改后指南」对照结果

| 检查编号与验证链路 | 目标开源仓（固定 SHA） | 原样基线（`before`） | 改后复验（`after`） |
|---|---|---|---|
| `P01`–`P06`：PR 四层无损预检（未跟踪冲突、子包尾随空白、`.rst`/`.md` Setext H1、混合空白／冲突）→ `docs/21` `precheck_sliding_replay.py` + `check_public.py` | `bottle@4bf4816`、`svelte@10fdca7`、`xyflow@a50bf03`、`oil-ui@6abfc51` | `0/6`（Bash 吞冲突/空白 `rc=0`；PS 5.1 遇 Setext 退 `2`） | `6/6` PASS（冲突与空白均退 `2`，Setext 退 `0` 且 `.git/index` 哈希零变化） |
| `P07`–`P11`：`docs/00` 单入口门禁与 `docs/24` 就绪度体检（已跟踪/暂存 Setext H1、宿主指令去重）→ `docs/06` `stop_verify.py` + `docs/21` `verify_receipt.py` + `docs/09` `triage_diff.py` + `validate_task.py` | `bottle@4bf4816`、`svelte@10fdca7`、`xyflow@a50bf03` | `0/5`（已跟踪 Setext 退 `2`；`xyflow` 误累加成 `29,000 B`） | `5/5` PASS（`xyflow` 精确去重为 `CODEX=700 B` / `CLAUDE=500 B`，下游收据全绿） |
| `P12`–`P15`：`migrations.md` Bash & PS 5.1 浅仓 `merge-base`/`--boundary` 截断与孤立分支门禁 | `bottle@4bf4816`、`xyflow@a50bf03`（关联 worktree 子包）、`oil-ui@6abfc51` | `0/4`（`G` 截断、`P1` 截断与孤立分支均漏放 `rc=0`） | `4/4` PASS（截断与孤立分支均退非零，补深后恢复 `1\t1` 退 `0`，健康线性浅分支 `0` 误报） |
| `P16`–`P21`：`docs/19` §6 零暂存红绿复验（扁平仓、未跟踪模块、恒真测试拦截）+ `prepare_git_delivery.py` Junction 阻断与 Blob 对账 | `bottle@4bf4816`、`oil-ui@6abfc51`、`xyflow@a50bf03`、`svelte@10fdca7` | `0/6`（误弹开发者 `stash@{0}`、漏拦恒真测试、放行 Junction `rc=0`） | `6/6` PASS（`refs/stash` 零变化、恒真测试退 `1`、Junction 退 `2` 且空 `stdout`） |
| `P22`–`P24`：六阶段跨模块全链路串联（`07` 切片 → `19` 红绿 → `24`/`00` → `upstream`/`migrations` → `21`/`09` → `validate_task`/`validate_relay`/`check_execution_snapshot`/`prepare_git_delivery`） | `bottle@4bf4816`、`oil-ui@6abfc51`、`xyflow@a50bf03` | `0/3` | `3/3` PASS |
| `R01`–`R08`：**第二独立仓零特例复用**（覆盖上述全部 4 簇缺陷与 8 步完整交付链路） | `floating-ui@c3042f1`（`packages/core`） | `0/8` | `8/8` PASS |
| **合计** | **5 座外部真实开源仓** | **`0/32`（耗时 `199.6s`）** | **`32/32` PASS** |

## 3. 适用条件与何时不适用

- **PR 无损预检与全层 Setext 豁免**：仅豁免 `.md`／`.rst` 中不含 `<<<<<<<`、`|||||||`、`>>>>>>>` 冲突头尾时的 `^={7,}$` Setext 标题下划线；源码文件（`.py`/`.ts`/`.js` 等）出现 `=======` 或文档内含行尾空白、真实冲突头尾仍以退出码 `2` 硬阻断。
- **浅仓迁移门禁**：适用于需要用 `git rev-list`／`git log`／`git cherry` 比较 `base` 与旧迁移 PR 差量的浅克隆环境；完整克隆（`--is-shallow-repository` 为 `false`）直接走常规 `merge-base` 即可。
- **零暂存红绿复验与跨平台分隔符／无 BOM `.ps1` 注释边界**：适用于在已有未提交修复与本地 `git stash` 的工作树上，验证新增 Python `unittest` 用例在 `HEAD` 未修基线必红、当前树必绿；Windows Git Bash 调原生 CPython 时 `PYTHONPATH` 必须按 `os.pathsep`（`;`）拼接主机路径（用 `:` 会导致 `C:/...` 盘符冒号与分隔符混淆触发 `ModuleNotFoundError`），且无 BOM 的 `.ps1` 代码块内注释须用 ASCII 结尾（防 Windows PowerShell 5.1 在 ANSI/GBK 代码页下把全角右括号 `）` 末字节与 `\n` 合并吞掉下一行语句）。涉及编译产物（`dist/`）或 `importlib.metadata` `entry-points` 的跨包回归仍按 [`decisions/verification.md`](../decisions/verification.md) 双独立构建／venv 流程执行。

**依据**：Git `2.56` `diff --check`／`merge-tree`／`rev-list --boundary` 与 Python `3.13` `unittest` 本地五仓隔离实跑记录（核实 2026-12-18；外部项目采用 0，独立盲评因配额冷却暂标未评）。
