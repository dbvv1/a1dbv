# 模板路径保护 Hook（`protect-paths.sh`）：原生 Windows Git Bash 两座公开仓前后对照实测（2026-12-13）

**结论**：将修改前的 `templates/generic/.claude/hooks/protect-paths.sh` 与 `protected-paths.txt` 装入真实公开仓 `pallets/click` 与 `pallets/itsdangerous`，在原生 Windows Git Bash 下跑 8 组编辑拦截场景，旧版仅过 **1/8**（默认仅安装 `python`、无 `jq`/`python3` 的 PATH 下全部退出 `1`；`.claude/protected-paths.txt` 首行带 Windows UTF-8 BOM 时静默跳过 `deny .env` 规则并直接放行；stdin JSON 带 UTF-8 BOM 抛 `JSONDecodeError` 退出 `1`）。补齐 `python` 回退与 rules／stdin UTF-8 BOM 剥离并同步通用、Unity、Unreal 三份模板脚本后，两座公开仓 **8/8 全部通过**，`tests/test_protect_paths.py`（新增 3 条回归）亦在原生 Windows Git Bash 下全绿。

**证据分层与限制**：本记录属于**外部公开仓实做**（两座浅克隆公开上游仓库临时副本 + 原生 Windows Git Bash 真实子进程）＋ `tests/test_protect_paths.py` 单元测试；**他仓采用 = 0**；独立盲评 = **未评（UNREVIEWED）**；**在线 Claude Code 会话运行态与 macOS 未验证**。

## 1. 实际读者入口与实验条件

- **读者入口**：[06 · Hooks、权限与护栏](../06-hooks-and-guardrails.md#1-为什么需要-hooks) 与模板 [`templates/generic/.claude/hooks/protect-paths.sh`](../../templates/generic/.claude/hooks/protect-paths.sh)（同步 Unity／Unreal 模板）。
- **测试环境**：原生 Windows Git Bash（`git version 2.56.0.windows.1`）、CPython `3.13.5`。
- **目标公开仓（浅克隆 `--depth 1`，安装模板 `.claude/hooks/protect-paths.sh` 与 `.claude/protected-paths.txt`）**：
  - **任务一（主验证）**：[`pallets/click`](https://github.com/pallets/click) @ `656c391b60c93f2cb052967f7e9c66a8d678900d`
  - **任务二（跨仓与 linked worktree 边界）**：[`pallets/itsdangerous`](https://github.com/pallets/itsdangerous) @ `672971d66a2ef9f85151e53283113f33d642dabd`（额外创建真实 linked `git worktree`，其中 `.git` 为文件）

## 2. 修改前后 8 组真实场景对照

修改前总耗时 **7.439 s**（**1/8** 通过）；修改后总耗时 **9.765 s**（**8/8** 通过）。

| # | 目标公开仓 | 真实读者场景 | 期望退出码 / 决定 | 修改前（结果 / 耗时 / 失败路径） | 修改后（结果 / 耗时） |
|---|---|---|---|---|---|
| 1 | `pallets/click` | Windows 仅 `python` PATH（无 `jq`/`python3`）编辑 `.env` | `0` / `deny` | ❌ `1` / `57.25 ms`（`需要 jq 或 python3`，默认 `onFailure: continue` 会放行） | ✅ `0` / `deny` / `495.91 ms` |
| 2 | `pallets/click` | Windows 仅 `python` PATH 编辑上游 `.github/workflows/tests.yaml` | `0` / `ask` | ❌ `1` / `55.12 ms`（`需要 jq 或 python3`） | ✅ `0` / `ask` / `499.37 ms` |
| 3 | `pallets/click` | `protected-paths.txt` 首行带 Windows UTF-8 BOM（`deny .env`） | `0` / `deny` | ❌ `0` / `null` / `338.36 ms`（**静默跳过首行并放行 `.env`**） | ✅ `0` / `deny` / `466.22 ms` |
| 4 | `pallets/click` | PowerShell 管道传入带 UTF-8 BOM 的 stdin JSON（`uv.lock`） | `0` / `ask` | ❌ `1` / `290.31 ms`（`Unexpected UTF-8 BOM`） | ✅ `0` / `ask` / `485.97 ms` |
| 5 | `pallets/click` | 仅 `python` PATH 编辑普通源码 `src/click/core.py` | `0` / 放行 | ❌ `1` / `57.23 ms`（`需要 jq 或 python3`） | ✅ `0` / 放行 / `378.69 ms` |
| 6 | `pallets/itsdangerous` | linked worktree 中编辑 `.git` 文件（仅 `python` PATH + BOM 规则） | `0` / `deny` | ❌ `1` / `57.36 ms`（`需要 jq 或 python3`） | ✅ `0` / `deny` / `505.95 ms` |
| 7 | `pallets/itsdangerous` | 反斜杠路径 `.github\workflows\tests.yaml`（仅 `python` PATH） | `0` / `ask` | ❌ `1` / `56.06 ms`（`需要 jq 或 python3`） | ✅ `0` / `ask` / `486.73 ms` |
| 8 | `pallets/itsdangerous` | 畸形 stdin JSON（负例必须失败） | `1` / 无输出 | ✅ `1` / `278.07 ms` | ✅ `1` / `266.67 ms` |

## 3. 写回模板的 2 处最小有效改动

1. **增加 `python` 解析器回退**：在 `jq`、`python3` 均不在 `PATH` 时回退到 `python`（并在 `json_paths()` 与 `decide()` 中统一调用 `"$parser"`），适配 Windows 官方 Python 安装包默认仅提供 `python.exe` 的环境。
2. **剥离 UTF-8 BOM（规则首行 + stdin JSON）**：读入 `input` 后剥离前导 `\xef\xbb\xbf` 且 Python 侧使用 `decode("utf-8-sig")`；读取 `protected-paths.txt` 时剥离首行前导 `\xef\xbb\xbf`，根治记事本／PowerShell 编辑规则文件导致首条 `deny` 规则静默失效。

## 4. 适用边界与未验证项

- **未验证（不外推）**：
  - 本脚本仍仅作 `Edit`/`Write`/`MultiEdit`/`NotebookEdit` 的辅助拦截，不拦截任意 Bash／MCP 写入，不解析符号链接，也不替代操作系统／容器沙箱与 `onFailure: "block"` 配置。
  - 若 Windows 主机同时存在失效的 Microsoft Store `WindowsApps/python3` 空壳占位符且排在有效 `python` 之前，仍需在系统“应用执行别名”关闭该占位符或安装 `jq`（本轮未改 `PATH` 探测以保持零额外子进程开销）。
  - macOS、在线 Claude Code 会话内真实工具调用与多用户跨仓采用均标为**未验证 / 0 采用**。
