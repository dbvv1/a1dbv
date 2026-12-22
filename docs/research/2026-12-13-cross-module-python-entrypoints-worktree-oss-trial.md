# Python `entry-points` 跨模块修改在 detached worktree 下的元数据泄漏与双重归属校验实测（2026-12-13）

**结论**：对于运行时通过 `importlib.metadata` 解析 `pyproject.toml` `[project.entry-points]` 的 Python 项目，按旧指引在 detached worktree 中使用“主仓共享 `.venv` + `PYTHONPATH=<wt>` + 仅校验 `pkg.__file__`”会出现**来源校验假绿（`rc=0`）但真实入口失败（`rc=1`）**——源码虽来自 worktree，`.dist-info` 元数据仍静默读取主仓；改为“每棵 worktree 独立 `venv --without-pip` + `uv pip install --offline --no-deps -e .` + 同时校验 `pkg.__file__` 与 `importlib.metadata.distribution(<dist>)._path`”后立即拦截元数据泄漏，新树通过目标 API/CLI 回归与未修改上游 `tests/test_syntax/extensions` 533/533（`0.949s`），旧树稳定复现缺失特性；而在无运行时 `entry-points` 的第二仓 `bottlepy/bottle@4bf4816` 上，保持轻量 `PYTHONPATH=<wt>` 即可跑通核心套件 122/122（`0.132s`），无需额外安装开销。

**证据分层**：本记录属于 **他仓实做**（在两座未修改上游工作树的公开 Python 仓库隔离副本上执行真实跨模块改造与对照）；**他仓采用 = 0**；**独立盲评 = 未评**（本地环境无可用外部评审后端，不造分数）。

## 1. 读入口与旧指引缺陷

目标读者入口为：
- `docs/decisions/verification.md`（“已有补丁：同一条回归要真正跑到旧/新两份实现”第 2 步）
- `docs/decisions/planning-and-tests.md`（“先测试”第 4 步）

旧指引要求 Python 跨模块 worktree 验证通过设置 `PYTHONPATH=<wt>` 并断言 `Path(pkg.__file__).resolve().is_relative_to(Path.cwd().resolve())` 来确保导入归属当前 worktree。这一规则对纯模块导入（如 `tomli`、`jinja2` 核心解析/编译）有效，但遗漏了 Python 打包生态中一类高频跨模块改动：**同时修改源码模块与 `pyproject.toml` `[project.entry-points]` 注册表**（插件发现、扩展短名、CLI 子命令）。

## 2. 主任务实测：`Python-Markdown/markdown@748c156`（3 文件跨模块）

- **基线提交**：`Python-Markdown/markdown@748c156`（隔离本地克隆，`dirty=0`），测试环境为原生 Windows（Python `3.13.5`、Git `2.56.0.windows.1`、`uv`）。
- **真实跨模块改动（提交 `d8effa6`，共 4 个文件）**：
  1. `markdown/core.py`：新增共享辅助函数 `r242_callout_tag`。
  2. `markdown/extensions/r242_callout.py`：跨模块导入 `markdown.core.r242_callout_tag` 实现自定义扩展 `CalloutExtension`。
  3. `pyproject.toml`：在 `[project.entry-points."markdown.extensions"]` 注册短名 `r242_callout = "markdown.extensions.r242_callout:CalloutExtension"`。
  4. `tests/test_r242_callout.py`：同时验证 Python API 短名入口（`markdown.markdown(..., extensions=["r242_callout"])`）与 CLI 入口（`python -m markdown -x r242_callout`）。

### Before vs After 对照结果

| 阶段 / 方案 | 来源校验结果 | 目标回归（API 短名 + CLI） | 未修改上游套件 | 耗时 / 现象 |
| --- | --- | --- | --- | --- |
| **Before B1**：主仓共享 `.venv` + `PYTHONPATH=<wt_new>` + 仅核 `markdown.__file__` | `rc=0`（**假绿**，`__file__` 在 `wt_new` 内） | `rc=1`（`failures=1, errors=1`） | 未放行 | `0.143s`；`entry_points()` 静默读取主仓 `.venv/.../markdown-3.11.4.dist-info`，找不到新短名 |
| **Before B2**：裸系统 Python + `PYTHONPATH=<wt_new>` | `__file__` 在 `wt_new` 内 | `rc=1`（`failures=1, errors=1`） | 未放行 | `0.164s`；未安装树无 `.dist-info`，短名注册表为空 |
| **After（防漏检查）**：对 B1 运行双重归属校验（`__file__` + `distribution("Markdown")._path`） | `rc=1`（**成功拦截泄漏**） | 未误放行 | — | 直接指出 `.dist-info` 仍落在主仓 `.venv`，阻断假绿 |
| **After（`wt_new`）**：`python -m venv --without-pip .venv_wt` + `uv pip install --offline --no-deps --python <py> -e .` + 双重校验 | `rc=0` | `rc=0`（2/2 PASS，`0.251s`） | `tests/test_syntax/extensions` **533/533 OK**（`0.949s`，`rc=0`） | worktree 隔离安装 `2.98s` |
| **After（`wt_old`）**：同隔离安装 + 仅拷入 `tests/test_r242_callout.py` | `rc=0` | `rc=1`（真实复现缺失特性，无导入错） | — | worktree 隔离安装 `2.81s` |

### 关键实操命令

```python
import importlib.metadata as md, pathlib, markdown

cwd = pathlib.Path.cwd().resolve()
pkg_path = pathlib.Path(markdown.__file__).resolve()
dist_path = pathlib.Path(md.distribution("Markdown")._path).resolve()
assert pkg_path.is_relative_to(cwd), f"code leak: {pkg_path}"
assert dist_path.is_relative_to(cwd), f"dist-info leak: {dist_path}"
```

Windows 工程排坑：在临时目录直接跑 `uv venv --seed` 偶发触发杀毒软件对 `uv-trampoline-*.exe` 的短暂占用（`os error -2147024786`）；改用标准库 `python -m venv --without-pip .venv_wt` 配 `uv pip install --offline --no-deps --python <wt_py> -e .` 既零网络依赖，又稳定在约 `2.9s`/worktree 完成。

## 3. 第二仓边界验证：`bottlepy/bottle@4bf4816`

为了避免把 3s/worktree 的隔离安装成本盲目泛化到所有 Python 仓库，在第二座未修改上游仓库 `bottlepy/bottle@4bf4816`（无运行时 `entry-points` 发现机制）上做边界验证：
- 在 detached worktree 中仅设置 `PYTHONPATH=<wt>` 与 `PYTHONNOUSERSITE=1`（零虚拟环境创建、零 editable 安装）。
- `bottle.__file__` 归属校验 `rc=0`。
- 运行原生核心测试模块（`python -m unittest test.test_router test.test_config test.test_formsdict test.test_app test.test_plugins test.test_route test.test_wsgi`）：**122/122 OK**（`0.132s`，`rc=0`）。

## 4. 适用边界与未验证范围

- **适用**：修改或消费 `pyproject.toml` / `setup.cfg` 中 `[project.entry-points]`、`console_scripts`、动态 `importlib.metadata.version()/distribution()` 的 Python 仓库。
- **不需升级（保持轻量 `PYTHONPATH=<wt>`）**：纯源码导入、不读取 `.dist-info` 元数据的 Python 模块仓库（如 `bottle`、`tomli`）。
- **未验证边界**：含原生 C/Rust 扩展（需 `maturin`/C 编译器重建）的多包 Python monorepo；以及 Linux/macOS 下 `uv venv --seed` 与 Windows 杀毒锁行为的差异。
