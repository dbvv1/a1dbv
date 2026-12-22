# 并行 worktree 语义整合指引在扁平 Python 布局与 `MERGE_HEAD` 清理上的双仓实测（2026-12-13）

**结论**：`docs/decisions/long-tasks.md` 原第 3–4 步并行 worktree 语义整合指引在两座非 `src/` 扁平布局公开 Python 仓库（`Python-Markdown/markdown@748c156` 与 `bottlepy/bottle@4bf4816`）上暴露出两处确定性失败：① 写死 `PYTHONPATH=<int-dir>/src` 与 `is_relative_to(Path.cwd() / 'src')` 导致两仓来源校验均误报 `AssertionError`（`rc=1`）；② `git merge --no-commit --no-ff` 会留下 `MERGE_HEAD` 与暂存改动，直接 `git worktree remove <int-dir>` 两仓均报 `rc=128`。改为自动识别 `src/`／扁平布局（`root = cwd/'src' if (cwd/'src').is_dir() else cwd`）并明确按状态用 `git merge --abort` + `git worktree remove`（或局部试修后 `--force`）清理后，两仓均准确截获跨模块语义破坏（`ImportError`）、契约对齐后跑通未修改上游套件（`markdown` 在隔离 `.venv_wt` 下 `533/533 OK`，`bottle` 轻量 `PYTHONPATH` 下 `122/122 OK`）且清理全退出 `0`。

**证据分层**：本记录属于 **他仓实做**（在两座未修改上游工作树的公开 Python 仓库隔离副本上执行零重叠双 worktree 跨模块整合对照）；**他仓采用 = 0**；**独立盲评 = 未评**（本地无可用外部评审后端，不造分数）。

## 1. 读入口与原指引缺陷

目标读者入口：`docs/decisions/long-tasks.md`（“接回产物，跑到真正的消费者”下的并行 worktree 语义整合四步）。

原指引仅在 `src/` 布局仓库（`pypa/packaging`）上验证，直接把两处假设写进了通用步骤：
1. 第 3 步将 Python 导入归属写死为 `<int-dir>/src`，未覆盖扁平根包（`markdown/`）与单文件根模块（`bottle.py`）。
2. 第 2 步使用 `git merge --no-commit --no-ff <branch-B>` 试合入，第 4 步仅写“清理临时整合 worktree”，未说明 `MERGE_HEAD` 与暂存区会阻断常规 `git worktree remove`。

## 2. 双仓 Before vs After 实测对照

环境：原生 Windows（Python `3.13.5`、Git `2.56.0.windows.1`、`uv`），两仓上游克隆均保持 `dirty=0`。每仓均构造零文件重叠的双写者跨模块改动（`agent-a` 重命名共享模块导出函数并更新自身测试，`agent-b` 在独立新文件引用旧函数名并写自身测试），各自单测均 `rc=0` 且 `git merge-tree --write-tree` 退 `0`。

| 仓库与布局 | 检查项 | Before（原指引） | After（改后指引） | 备注 / 耗时 |
| --- | --- | --- | --- | --- |
| **`Python-Markdown/markdown@748c156`**（扁平根包 `markdown/`） | 来源归属校验 | `rc=1`（`AssertionError: not under src`） | `rc=0`（自动定位 `<int-dir>`） | `agent-a`/`agent-b`/`merge-tree` 均为 `0` |
| `Python-Markdown/markdown@748c156` | 跨模块语义截获与契约对齐 | 被来源误报阻断 | 截获 `ImportError`（`rc=1`）→ 修齐后 `2/2 PASS`（`0.089s`） | — |
| `Python-Markdown/markdown@748c156` | 未修改上游套件（`tests/test_syntax/extensions`） | — | 裸 `PYTHONPATH` 报 `182 errors`（缺 `.dist-info`）；隔离 `.venv_wt` + `-t .` **`533/533 OK`**（`0.878s`） | `.venv_wt` 建树 `2.85s`，双重校验 `rc=0` |
| `Python-Markdown/markdown@748c156` | 清理整合 worktree | `git worktree remove` 报 **`rc=128`**（`contains modified or untracked files`） | `merge --abort`（`0`）+ `worktree remove`（`0`）；局部试修后 `--force`（`0`） | 无残留 worktree |
| **`bottlepy/bottle@4bf4816`**（单文件根模块 `bottle.py`） | 来源归属校验 | `rc=1`（`AssertionError: not under src`） | `rc=0`（自动定位 `<int-dir>`） | `agent-a`/`agent-b`/`merge-tree` 均为 `0` |
| `bottlepy/bottle@4bf4816` | 跨模块语义截获与上游核心套件 | 被来源误报阻断 | 截获 `ImportError`（`rc=1`）→ 修齐后 `2/2`（`0.114s`）+ 7 组核心套件 **`122/122 OK`**（`0.093s`） | 无 `entry-points`，保持轻量 `PYTHONPATH` |
| `bottlepy/bottle@4bf4816` | 清理整合 worktree | `git worktree remove` 报 **`rc=128`** | `merge --abort`（`0`）+ `worktree remove`（`0`）；局部试修后 `--force`（`0`） | 无残留 worktree |

## 3. 适用边界与未验证范围

- **自动布局识别**：`root = (cwd / 'src') if (cwd / 'src').is_dir() else cwd` 同时兼容 `src/` 布局（如 `pypa/packaging`）与扁平布局（如 `markdown`、`bottle`）；若仓库为多包 monorepo（源码在 `packages/<pkg>/src`），需显式指向对应子包根。
- **是否需要隔离 `.venv_wt`**：在 `Python-Markdown` 实测中，仅改普通导入且只跑目标单测时扁平 `PYTHONPATH` 足够，但跑未修改上游 `tests/test_syntax/extensions`（依赖 `importlib.metadata` 发现内置扩展）时裸 `PYTHONPATH` 会因缺 `.dist-info` 报 182 项错误，必须启用每 worktree 隔离 editable 安装；而无运行时 `entry-points` 的 `bottle` 保持轻量 `PYTHONPATH` 即可跑通核心套件。
- **未验证边界**：3 个及以上分支的 octopus 并行合并、含数据库 schema 并发迁移或需重装 lockfile 的依赖冲突、以及 POSIX 下符号链接目录对 `worktree remove` 的影响。
