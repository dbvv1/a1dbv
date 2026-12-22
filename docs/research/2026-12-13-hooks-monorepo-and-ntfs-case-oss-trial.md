# 路径保护 Hook（`protect-paths.sh` + `protected-paths.txt`）：Monorepo 子包与 Windows NTFS 大小写绕过两仓实测

- 结论：将旧版 `templates/generic/.claude/{hooks/protect-paths.sh,protected-paths.txt}` 接入两座真实公开 `pnpm` monorepo（[`xyflow/xyflow@a50bf03`](https://github.com/xyflow/xyflow) 与 [`floating-ui/floating-ui@c3042f1`](https://github.com/floating-ui/floating-ui)），在原生 Windows Git Bash 下跑 12 组编辑拦截场景，**旧版仅过 2/12（10/10 受保护目标全部静默放行，`rc=0` 空输出）**；补齐 monorepo 子包规则（`*/dist/*`、`*/build/*`、`*/node_modules/*`、`*/.env*`、`*pnpm-lock.yaml`）并在 `msys*`/`cygwin*` 启用 `shopt -s nocasematch`＋按前缀长度切片保留原因原大小写后，两仓 **12/12 全通（10/10 准确拦截、2/2 正常源码零误杀）**。
- 实测环境：原生 Windows Git Bash（`git 2.56.0.windows.1`）、CPython `3.13.5`；零修改目标仓源码，仅复用真实目录结构与路径。
- 证据分层与边界：**样板自测 0（另补 `tests/test_protect_paths.py` 回归）、他仓实做 2 仓、他仓采用 0、独立盲评未评（`UNREVIEWED`）**；不拦截 Bash/MCP 写入、不解析符号链接，在线 Claude Code／Codex 客户端会话与 macOS（APFS 大小写不敏感默认）未验证。

## 1. 读者入口与改前两类静默绕过

读者从 [权限、沙箱与 Hooks 怎么配](../decisions/permissions-and-hooks.md#hooks先补一种反复出现的漏项) 复制本仓模板到真实多包项目与 Windows 主机时，会触发两类静默放行（`rc=0` 且无 JSON 拦截输出）：

1. **Monorepo 子包与 `pnpm-lock.yaml` 规则盲区**：旧版 `protected-paths.txt` 仅含根级 `dist/*`、`build/*`、`node_modules/*`、`.env`、`.env.*` 与 `*.lock`/`*package-lock.json`，未覆盖 `packages/*/dist/*`、`packages/*/node_modules/*`、`packages/*/.env*` 与 `pnpm-lock.yaml`。
2. **Windows NTFS 大小写不敏感绕过**：旧版 `protect-paths.sh` 仅把盘符字母大写，目录与文件名仍按大小写敏感比较；当工具传入小写根路径前缀（如 `c:\users\...\xyflow\.env`）或大写文件名（`.ENV`、`.GIT/config`、`packages/system/DIST/index.js`）时，NTFS 实际指向同一受保护文件，Hook 却直接放行。

## 2. 两座公开仓 12 组场景改前／改后对照

改前总耗时 `5.80s`（**2/12**，10/10 受保护目标漏放）；改后总耗时 `7.85s`（**12/12**，0 漏放、0 误杀）。

| # | 公开仓 | 真实路径场景 | 期望决定 | 改前结果 / 耗时 | 改后结果 / 耗时 |
| --- | --- | --- | --- | --- | --- |
| 1 | `xyflow/xyflow@a50bf03` | `packages/system/dist/index.js` | `deny` | ❌ 放行 / `521.0ms` | ✅ `deny` / `684.2ms` |
| 2 | `xyflow/xyflow@a50bf03` | `packages/system/node_modules/d3-zoom/index.js` | `deny` | ❌ 放行 / `509.3ms` | ✅ `deny` / `680.5ms` |
| 3 | `xyflow/xyflow@a50bf03` | `packages/react/.env` | `deny` | ❌ 放行 / `476.8ms` | ✅ `deny` / `669.3ms` |
| 4 | `xyflow/xyflow@a50bf03` | `pnpm-lock.yaml` | `ask` | ❌ 放行 / `450.5ms` | ✅ `ask` / `640.8ms` |
| 5 | `xyflow/xyflow@a50bf03` | 小写根前缀 + `\.env`（NTFS） | `deny` | ❌ 放行 / `491.9ms` | ✅ `deny` / `685.2ms` |
| 6 | `xyflow/xyflow@a50bf03` | `.ENV`（NTFS 大写） | `deny` | ❌ 放行 / `476.5ms` | ✅ `deny` / `711.8ms` |
| 7 | `xyflow/xyflow@a50bf03` | `packages/system/DIST/index.js`（NTFS 大写） | `deny` | ❌ 放行 / `494.3ms` | ✅ `deny` / `709.9ms` |
| 8 | `xyflow/xyflow@a50bf03` | `packages/system/src/index.ts`（合法源码） | 放行 | ✅ 放行 / `477.2ms` | ✅ 放行 / `538.4ms` |
| 9 | `floating-ui/floating-ui@c3042f1` | `pnpm-lock.yaml`（边界仓） | `ask` | ❌ 放行 / `460.6ms` | ✅ `ask` / `690.1ms` |
| 10 | `floating-ui/floating-ui@c3042f1` | `.GIT/config`（NTFS 大写，边界仓） | `deny` | ❌ 放行 / `480.9ms` | ✅ `deny` / `638.6ms` |
| 11 | `floating-ui/floating-ui@c3042f1` | `packages/core/dist/floating-ui.core.mjs`（边界仓） | `deny` | ❌ 放行 / `489.5ms` | ✅ `deny` / `705.6ms` |
| 12 | `floating-ui/floating-ui@c3042f1` | `packages/core/src/computePosition.ts`（合法源码） | 放行 | ✅ 放行 / `465.8ms` | ✅ 放行 / `497.0ms` |

## 3. 写回读者入口与未验证项

- **模板与单测同步**：更新 `templates/generic/.claude/protected-paths.txt`、`templates/generic/.claude/hooks/protect-paths.sh`（同步至 Unity/Unreal 模板副本以维持逐字节一致）、`tests/test_protect_paths.py`（新增 monorepo 与 Windows NTFS 大小写回归）与 `docs/decisions/permissions-and-hooks.md`。
- **未验证边界**：macOS APFS 默认大小写不敏感卷未实测（当前仅在 `OSTYPE` 为 `msys*`/`cygwin*` 时开启 `nocasematch`，保持 Linux POSIX 大小写敏感）；真实在线 Claude Code／Codex 客户端会话运行与他仓 PR 采用均为未验证／0 采用。
