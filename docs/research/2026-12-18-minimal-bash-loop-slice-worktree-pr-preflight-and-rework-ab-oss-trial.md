# 极简 Bash 循环宽限捕获、隔离切片 Worktree、PR 无损预检与返工/配对审计跨模块实测（2026-12-18）

**结论（前三行）**：
1. 针对五份读者入口实测复现的 4 类跨模块失败基线（`docs/01-agents/open-source-agents.md` 在 Windows 把 ` ```bash ` 交给 `cmd.exe`、遇 `.cmd` 验证器报 `WinError 2` 且宽限轮漏跑验证器与收据；`docs/07-workflows.md` 隔离切片缺 `node_modules`、丢子包 `cwd` 且漏判 Jest `Tests:` 与 Vitest 乱序跳测；`docs/decisions/upstream-contributions.md` 预检放行未跟踪冲突标记且临时树混入本地缓存导致与 `TreeBoundVerificationReceipt` 失步；`docs/11` 子包 `git log` 串包全仓且浅克隆 `0%` 返工假绿、`docs/19` 漏认 Codex/Gemini 包含式缓存与 `tests_ran=0` 假通过），在根层统一修复并串联 9 个未修改下游验收入口完成 32 项端到端复验（原样指南 **`2/32`** → 改后指南 **`32/32`**，含 `floating-ui@c3042f1` 与 `oil-ui@6abfc51` 第二次独立复用 `8/8`）。
2. **谁应选哪种做法／何时不适用**：自建极简纯 Shell 编码循环需兜底步数截停补丁并接树绑定收据用 [01-agents/open-source-agents §5.1](../01-agents/open-source-agents.md#51-为什么-100-行纯-bash-循环能打赢万行抽象框架)（**不替代**内核沙箱与原生上下文压缩）；在本地或 Monorepo 子包跑长程二改切片用 [07 §7 `run_isolated_slice.sh`](../07-workflows.md)；提交 PR 前做零写入格式与合并冲突预检用 [upstream-contributions](../decisions/upstream-contributions.md#实现到投稿让-agent-产出可审材料)（**不替代**合并后构建与语义回归）；团队 Git 窗口返工观测与跨客户端 A/B 配对统计审计分别用 [11](../11-community-pulse.md#用本地-git-历史替代主观体感的-14-天返工率自测) 与 [19 §11](../19-experiments.md#11-在自有仓库跑同题对照实验的防自欺脚本冷热缓存分离--坏版必红校准)。
3. **证据分层**：本仓 10 套确定性单测（`283` 项）与脚本 `--selftest` 属**样板自测**；跨 `sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、`floating-ui/floating-ui@c3042f1`、`bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51` 五座公开仓库的 32 项前后对照属**外部公开仓库跨模块实测**；**他仓采用 = 0**；独立第三方盲评因本地评审器配额 `429` 冷却记为**未评（`UNREVIEWED`）**。

## 1. 四类真实失败基线与根层修复对照

| 读者链路 | 实测复现的原样失败基线（`before`: `2/32`） | 根层修复与跨模块对齐（`after`: `32/32`） |
|---|---|---|
| **① `open-source-agents.md` `run_minimal_bash_loop` → 未修改 `docs/21` / `validate_relay` / `validate_task`** | Windows 下 `os.name == "nt"` 调 `shell=True`（`cmd.exe`），执行 `export`／heredoc 报错且 `echo "COMPLETE_TASK"` 保留引号导致循环耗尽；`["npx", "vitest", ...]` 抛 `[WinError 2]`；放行零测／跳测 `rc=0` 假绿与 `.git/hooks` 篡改；步数截停仅查裸 `git status --porcelain`（把 `.turbo`／`.claude_review_state.json` 误判为有补丁，真补丁也不跑验证器与收据） | Windows 优先定位 Git Bash 执行 `bash -c` 并固定 `stdin=DEVNULL`；自动解析 `node_modules/.bin` 与 `.cmd`；剥离 `Test Files`/`Test Suites` 汇总行、阻断零测与跳测假绿；校验 `git-common-dir` 控制面摘要；宽限轮按 11 项 `:(glob,exclude)**/...` 规范 `tree_sha` 过滤缓存噪音，对真补丁复跑验证器产出 `step_cap_verified_patch` 与 `TreeBoundVerificationReceipt` |
| **② `docs/07` `run_isolated_slice.sh` → 未修改 `docs/21` / `docs/09` / `validate_relay` / `validate_task`** | `svelte@10fdca7` 新建切片 worktree 缺 `node_modules` 导致 `[1/3]` Vitest 直接失败；从 Monorepo 子包（如 `packages/system`）启动时 `pushd "${WT_DIR}"` 丢失 `git rev-parse --show-prefix` 子包相对目录；收据解析器漏匹配带冒号的 Jest `Tests: 8 passed`（误报 `rc=5` 零测）及前置 `Tests 1 skipped \| 5 passed`／尾置 `\| 1 todo` | 保留 `SUBDIR_PREFIX` 在目标子包目录执行三阶段命令，同时保持 `tree_sha` 与 `control_plane_digest` 锚定仓根；自动挂载并在基线失败回滚 `git worktree remove --force` 前优先卸载 `node_modules` Junction／符号链接（零污染宿主）；补齐 Jest `Tests:` 与乱序 Vitest `skipped/todo/cancelled` 解析 |
| **③ `upstream-contributions.md` Bash & PowerShell 5.1 PR 无损预检 → 未修改 `docs/21` `precheck_sliding_replay`** | 三条工作树／暂存区 `git diff --check` 全部漏检**未跟踪新文件**中的 `<<<<<<<` 冲突标记与行尾空白（假绿 `rc=0`）；临时索引 `git add -A` 混入 `.claude_review_state.json`／`.turbo`／`.svelte-kit` 导致 `$tree` 与 `TreeBoundVerificationReceipt` 不一致；子目录无初始 `.git/index` 时 `cp` 失败且 PowerShell 缺 UTF-8 输出编码与 `$LASTEXITCODE` 闭锁 | 统一用 `--path-format=absolute --git-path` 锚定索引（缺初始 `index` 自动回退 `git read-tree HEAD`），在仓根按 11 项 `:(glob,exclude)**/...` 暂存临时索引后跑 `diff --cached --check "$base"` 一次覆盖四层改动，使 `$tree` 与 `docs/21` 滑窗预检完全一致，并加固 PowerShell UTF-8 与逐步状态码闭锁 |
| **④ `docs/11` 14 天返工率 & `docs/19` 同题配对统计审计** | `docs/11` 传入 `oil-ui` 子包目录时 `git -C <subpkg> log` 未加路径限定导致串包扫描全仓 136 次提交，把 `pnpm-lock.yaml`／`CHANGELOG.md` 计入源码返工，且对浅克隆 `svelte@10fdca7` 静默输出 `0.0` 无告警；`docs/19` 漏认 OpenAI/Codex `cached_input_tokens` 与 Gemini `cachedContentTokenCount` 包含式缓存（误报 `CACHE_CONFOUNDING`）且放行 `tests_ran=0` 假通过 | `docs/11` 自动将子包目录映射为 `:(top)<subpath>`（支持可重复 `--scope`）、默认剥离锁文件与 `CHANGELOG` 噪音并对浅克隆输出 `SHALLOW_CLONE_INCOMPLETE_WINDOW`（支持 `--fail-on-shallow`）；`docs/19` 自动归一跨厂商包含式／排他式缓存字段并拦截 `tests_ran=0` 与 `--forbid-skipped` 跳测假绿 |

## 2. 第二次独立复用与未修改下游验收链（`R01`–`R08`）

- **`floating-ui/floating-ui@c3042f1`（第二座 TypeScript Monorepo 独立复用）**：
  - 从 `packages/core` 子包启动 `run_isolated_slice.sh`，保留子包工作目录并精准解析 Jest `Tests: 49 passed`，产出的收据一次通过未修改 `docs/21`、`docs/09 --scope packages/core --enforce-receipt`、`validate_relay.py`（并拦截 `packages/dom` 越界写）、`validate_task.py` 与 `check_execution_snapshot.py`（`R01`）；
  - `run_minimal_bash_loop` 在 Windows 执行 POSIX 管道补丁并在步数截停时由宽限轮验证产出 `step_cap_verified_patch` 收据，打通至 `check_public.py --diff` 与 `prepare_git_delivery.py` 全交付链（`R02`）；
  - `packages/core` 子目录内运行 Bash 与 PowerShell 双端 PR 预检拦截未跟踪冲突标记，干净树哈希与规范 `tree_sha` 严格一致（`R03`）；未修改 `docs/22` 子包导出臂与 Codex `cached_input_tokens` 包含式臂经 `docs/19 --fail-on-confound --forbid-skipped` 审计 `cache_hit_gap=0.0`（`R04`）。
- **`oil-oil/oil-ui@6abfc51`（136 次完整提交多技能仓独立复用）与脚本双模式自检**：
  - 从 `skills/oil-motion-effect` 子包嵌套串联 `run_isolated_slice.sh` 与 `run_minimal_bash_loop`（含 `export` 与带引号 `"COMPLETE_TASK"`），一次通过全套未修改下游交付验收器（`R05`）；
  - `docs/11 --fail-on-shallow` 在完整历史 `oil-ui/skills` 目录上严格收敛于 `skills/*` 路径（`rc=0`），并对 `--depth 1` 浅克隆副本精准返回 `rc=1`（`R06`）；
  - 关联 `git worktree` 子目录内双端 PR 预检排除 `.claude_review_state.json`/`.cache` 噪音并原样输出 UTF-8 中文冲突路径 `skills/中文技能契约.md`（`R07`）；3 份内联 Python 脚本均保持 `0` AST `assert` 并通过 `-B`／`-B -O` `--selftest`，2 份 Bash 配方通过 `bash -n`（`R08`）。

## 3. 适用边界与未验证项

- **环境与依赖**：原生 Windows 11 + Python `3.13.5` + Git Bash + PowerShell `5.1` + Node `v22.23.2` 实测通过；本机未装 `jq` CLI（`protect-paths.sh` 的 `jq` 分支维持**未运行**），浅克隆冻结对象套件 `test_absorption_batch` 维持**未运行**。
- **执行与统计边界**：`run_minimal_bash_loop` 与 `run_isolated_slice.sh` 负责工作树收据、控制面完整性与路径防呆，**不构成**对抗不可信代码越权的 OS 容器沙箱；`upstream-contributions.md` 预检退出 `0` 仅证明格式与三路文本合并无冲突，**不替代**合并后编译与跨模块行为测试；在线跨模型配对净收益、**他仓采用（= 0）**与独立第三方盲评（配额 `429` 冷却，**未评 `UNREVIEWED`**）均显式区分。
