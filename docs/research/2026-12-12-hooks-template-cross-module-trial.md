# 2026-12-12 权限与路径 Hook 跨模块模板实测（`permissions-and-hooks` → `templates/generic/.claude/`）

**结论**：按 [权限、沙箱与 Hooks 怎么配](../decisions/permissions-and-hooks.md#hooks先补一种反复出现的漏项) 将 [`templates/generic/.claude/`](../../templates/generic/.claude/settings.json) 完整复制到两套独立隔离代码仓（普通英文仓 + 含空格与中文目录名 `我的项目 app` 仓），在原生 Windows Git Bash 清洁环境（无 `jq`、未设 `PYTHONIOENCODING`/`PYTHONUTF8`）实测 [`protect-paths.sh`](../../templates/generic/.claude/hooks/protect-paths.sh) 时，修改前仅通过 **`2/10`**（非 UTF-8 区域下 `[[:cntrl:]]` 将中文 UTF-8 字节 `0x80..0x9F` 误判为控制字符导致 `dist/文件.txt`/`.env.中文`/中文目录仓报 `无效文件路径` `rc=1` 故障放行；未设 `CLAUDE_PROJECT_DIR` 时 `$(pwd)` 返回 `/tmp/...` 或 `/c/...`，与 Windows `C:\...` 路径前缀失配静默 `rc=0` 放行 `.env`、`.git/config` 与 `dist/*`）。修复 ASCII 控制字符显式匹配、`python3` 子进程 UTF-8 二进制读写、`pwd -W` 优先与 MSYS/Cygwin 盘符前缀规范化后，两套隔离仓同一 10 项实测 **`10/10`** 通过，本仓既有测试入口 `tests/test_protect_paths.py`、`tests/test_protect_drive_case.py` 与 `tests/test_template_portability.py`（常规与 `python -O`）全绿通过。
**证据分层与未验证边界**：本轮属**本仓可复用模板在独立隔离仓的修改前后实测 + 既有单元测试回归**；**他仓实际采用 = 0**；**独立第三方盲评未评（`UNREVIEWED`）**；真实 Claude Code / Codex 客户端进程调度、`onFailure: "block"` 与 WSL2/容器沙箱行为仍标为**未验证**（遵循 `AGENTS.md` L15/L16/L21/L30/L55）。

## 1. 实际读者入口与两条实测任务

- **读者入口**：`docs/decisions/permissions-and-hooks.md`（「经常误改生成文件」→ `templates/generic/.claude/settings.json`、`protected-paths.txt`、`hooks/protect-paths.sh`）。
- **任务 1（英文隔离仓 `repo-alpha`，7 项核心故障与绕过用例 `T1_01–T1_07`）**：完整复制 `templates/generic/.claude/` 至独立临时目录，在未设 `PYTHONIOENCODING`/`PYTHONUTF8` 且仅 `python3` 可用的原生 Windows Git Bash 下，依次投喂 UTF-8 非 ASCII 路径（`dist/文件.txt`、`.env.中文`）、中文原因校验，以及 `CLAUDE_PROJECT_DIR` 缺失或混用 `/c/...` 与 `C:\...` 访问 `dist/bundle.js`、`.env`、`.git/config` 与相对 `../dist/bundle.js`。
- **任务 2（第二真实边界仓 `我的项目 app` + POSIX 不变量 `T2_01–T2_03`）**：验证含空格与中文的仓库目录名下 `.env.local` 拦截与正常源码 `src/index.ts` 零误报放行，并确认 POSIX 路径大小写敏感（`/project` vs `/Project`）不退步。

## 2. 修改前后对照（Before `2/10` → After `10/10`）

| 用例 | 真实读者场景 | 修改前（Before） | 修改后（After） | 根因与改法 |
| :--- | :--- | :--- | :--- | :--- |
| `T1_01` | 清洁环境拦截 `dist/文件.txt` | `rc=1`（**故障放行**） | `rc=0` `deny` | `case *[$'\x01'-$'\x1f'$'\x7f']*` 替代 `[[:cntrl:]]` + `python3` UTF-8 字节读写 |
| `T1_02` | 清洁环境拦截 `.env.中文` | `rc=1`（**故障放行**） | `rc=0` `deny` | 同上，消除非 UTF-8 区域控制字符误判与 CP936 解码失败 |
| `T1_03` | 规则含中文原因的 JSON 输出 | `rc=0` `deny` | `rc=0` `deny`（含 `构建产物`） | `decide()` 同步显式 UTF-8 字节输出 |
| `T1_04` | 未设 `CLAUDE_PROJECT_DIR` + `C:\...\dist\bundle.js` | `rc=0` 空输出（**静默放行**） | `rc=0` `deny` | `ROOT` 改用 `pwd -W 2>/dev/null \|\| pwd` + MSYS `/[a-zA-Z]/*` 规范化 |
| `T1_05` | `CLAUDE_PROJECT_DIR=/c/...` + `C:\...\.env` | `rc=0` 空输出（**静默放行**） | `rc=0` `deny` | 同上，修复盘符前缀失配 |
| `T1_06` | `CLAUDE_PROJECT_DIR=C:\...` + `cwd=/c/.../src` + `../dist/bundle.js` | `rc=0` 空输出（**静默放行**） | `rc=0` `deny` | `cwd` 同步走 MSYS 盘符规范化 |
| `T1_07` | `CLAUDE_PROJECT_DIR=/c/...` + `C:\...\.git\config` | `rc=0` 空输出（**静默放行**） | `rc=0` `deny` | 同上，保护 `.git/config` 不漏检 |
| `T2_01` | 中文含空格仓 `我的项目 app` 拦截 `.env.local` | `rc=1`（**故障放行**） | `rc=0` `deny` | UTF-8 + MSYS 路径联合修复 |
| `T2_02` | 中文含空格仓放行正常 `src/index.ts` | `rc=1`（**误报错**） | `rc=0` 空输出（正常放行） | 消除中文路径误崩溃 |
| `T2_03` | POSIX `/project` vs `/Project/dist/a.js` | `rc=0` 不匹配（通过） | `rc=0` 不匹配（保留） | 仅转换单字母盘符 `/[a-zA-Z]/*`，不影响多字母 POSIX 路径 |

## 3. 适用边界与已知局限

- **何时适用**：团队把 `templates/generic/.claude/` 放入本地仓库，用于拦截编辑工具误改 `.git`、`dist/*`、`build/*`、`.env` 等受保护路径（跨 macOS / Linux / 原生 Windows Git Bash，无论是否安装 `jq`）。
- **何时不适用 / 未验证**：本 Hook 仅作用于 `Edit|Write|MultiEdit|NotebookEdit` 类编辑工具，**不覆盖** Bash 写入、符号链接跳转或 MCP 文件工具；默认故障放行策略下若需严格阻断仍须结合客户端原生权限、`onFailure: "block"`（Claude Code v2.1.295+）或容器/WSL2 沙箱隔离；真实 Claude Code / Codex 客户端端到端接入与外部仓库实际采用均标为**未验证 / 0**。
