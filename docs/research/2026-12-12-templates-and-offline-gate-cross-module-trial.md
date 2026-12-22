# 模板采用入口与离线门禁跨模块实测（2026-12-12）

**结论**：在原生 Windows（Python 3.13 + Git Bash 5.3.15）实测 `templates/README.md` 最小包拷贝、领域叠加空目录配方与 `scripts/check_offline.py` 边界时，发现了 1 处真实运行时失效：`domains/game-dev/{unity,unreal}/templates/README.md` 空目录配方中未加引号的 `case` 反斜线模式 `*\\*` 在 GNU Bash 5.3（Cygwin/MSYS2）下会漏拦 `\\server\share\project` 与 `new\project`，导致未转换路径绕过守卫并触发 `mkdir`（`test_template_overlay.py` 失败 4/10 子项）。
**改法与结果**：将两处空目录配方的反斜线模式改为 POSIX 标准的单引号 `*'\'*` 并把原生 Windows 边界写回 `templates/README.md` 后，`test_template_overlay.py` 从失败 4 项转为 14/14 全部通过，`test_template_portability.py` 5/5 通过，全仓 `*.sh` 的 `bash -n` 语法检查全部通过。
**诚实边界**：本轮仅覆盖离线/隔离临时目录与本地脚本实测，**未验证**真实 AI 客户端会话加载、生产项目长期采用或外部仓库采纳（外部采纳数 = 0），且独立盲审状态为**未评**；原生 Windows 上 `scripts/check_offline.py` 仍按设计 `exit 2` 阻断，不构成完整 POSIX 离线门禁。

## 1. 实测入口与对照设计

依据仓库约束（`AGENTS.md` L15 实证、L16 诚实、L21 第 3 层直接可用、L55 回归、L56 离线入口），按真实读者路径设计两组跨模块任务：

- **主任务（模板采用与叠加）**：从 [`templates/README.md`](../../templates/README.md) 出发，在原生 Windows Git Bash 下执行：
  1. 「核心决策最小包」原文命令（空目录、已有 `AGENTS.md`/`CLAUDE.md` 跳过不覆盖、含中文与空格路径）；
  2. `tests/test_template_portability.py`（最小包与 Codex Skill 独立复制后的链接完整性）；
  3. `tests/test_template_overlay.py`（从 `domains/game-dev/{unity,unreal}/templates/README.md` 提取空目录叠加配方并验证权限基线、符号链接拒绝与 Windows 路径语法拒绝）。
- **第二边界任务（完整离线入口与全仓脚本扫盘）**：从 `AGENTS.md` L56 指向的 [`scripts/check_offline.py`](../../scripts/check_offline.py) 出发，实测原生 Windows 下的预检阻断行为、`tests/test_check_offline.py` 以及全仓所有 `*.sh` 的 `bash -n` 语法检查。

## 2. 修改前失败路径与根因

| 实测项 | 修改前结果 | 失败路径与根因 |
|---|---|---|
| 最小包拷贝（空目录 / 跳过已有 / 中文空格路径） | 3/3 通过（0.92s） | 原文命令在 Git Bash 下能正确跳过已有文件并处理中文与空格路径 |
| `tests/test_template_portability.py` | 5/5 通过（0.74s） | 文档旧记录仍写“4 项测试通过”，与现行 5 项测试脱节 |
| `tests/test_template_overlay.py` | **失败（failures=4）** | `test_windows_path_syntax_is_rejected_before_any_write` 中，`case "$TARGET" in [A-Za-z]:*|*\\*)` 在 GNU Bash 5.3.15（x86_64-pc-cygwin）下仅靠 `[A-Za-z]:*` 拦住了盘符路径，而 `*\\*` 漏拦了 `\\server\share\project` 与 `new\project`（2 路径 × 2 领域 = 4 处绕过守卫触发 `mkdir`） |
| `scripts/check_offline.py`（原生 Windows） | `exit 2` 阻断（0.13s） | 预检明确报 `POSIX with /bin/bash is required` 与 `missing required commands: jq`，未执行任何阶段；此前入口文档未写清原生 Windows 子集命令与非等价声明 |
| `tests/test_check_offline.py` | 24 项通过（skip=2，0.52s） | 2 项 POSIX 进程组信号清理用例在非 POSIX 平台跳过 |
| 全仓 `*.sh` `bash -n` 语法检查 | 全部通过（0.73s） | 无语法错误 |

## 3. 最小改法与修改后复测

1. **修复空目录叠加配方的反斜线守卫**：在 `domains/game-dev/unity/templates/README.md` 与 `domains/game-dev/unreal/templates/README.md` 中，将 `case "$TARGET" in [A-Za-z]:*|*\\*)` 改为 POSIX 标准的 `[A-Za-z]:*|*'\'*)`，在 `bash` 与 `bash --posix` 下对 5 类非法 Windows 路径全部拒绝、3 类合法 POSIX 路径全部放行（8/8）。
2. **回写实际读者入口**：在 [`templates/README.md`](../../templates/README.md) 更新测试数（4 → 5）、补充 Windows Git Bash 最小包与 `*'\'*` 兼容边界，并写明 `scripts/check_offline.py` 在原生 Windows 上 `exit 2` 阻断及跨平台子集命令的非等价范围。

## 4. 证据分层与适用边界

- **本仓离线/隔离自测（已验证）**：临时目录最小包拷贝（3/3）、`test_template_portability.py`（5/5）、`test_template_overlay.py`（14/14，修复前 4 项失败）、`test_check_offline.py`（24 项运行、2 项非 POSIX 跳过）、`check_repo.py`、`check_public.py`、`test_check_repo.py` 与全仓 `bash -n`。
- **真实客户端 / 生产项目（未验证）**：未在真实 Claude Code / Codex 客户端会话中验证指令加载、Skill 发现或模型返工率变化。
- **外部仓库采用（0）**：尚未有独立外部仓库采用本轮改动。
- **独立盲审（未评）**：本轮未调用独立盲审模型，保持 `UNREVIEWED`。
