# 跨 3 个上游开源仓检验 `protect-paths.sh`：Windows `\\?\` 扩展长路径绕过与 Python／子模块规则（2026-12-13）

**结论：在原生 Windows Git Bash 下对 2 个 Python 上游仓（`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`）与 1 个 TypeScript 上游仓（`oil-oil/oil-ui@6abfc51`）运行 24 组 PreToolUse 路径拦截对照（每仓 7 个受保护目标 + 1 个良性源码），旧版模板仅通过 `3/24`（仅 3 项良性对照通过，21/21 受保护目标全部静默返回 `rc=0` 放行）；修复 `normalize_path()` 对 `\\?\C:\...` 与 `\\.\C:\...` 盘符前缀的规范化并在 `protected-paths.txt` 补齐 `.venv/*`、`__pycache__/*`、`*/.git` 后，三仓达 `24/24` 且良性对照 0 误报。**

本记录验证读者入口 [权限、沙箱与 Hooks 怎么配](../decisions/permissions-and-hooks.md) 与配套模板 `templates/generic/.claude/hooks/protect-paths.sh`、`templates/generic/.claude/protected-paths.txt`（并同步 `domains/game-dev/{unity,unreal}/templates/.claude/hooks/protect-paths.sh` 保持字节一致）。

## 1. 验证分层与状态声明

| 证据类别 | 本次状态 | 说明 |
|---|---|---|
| **他仓实做** | 已执行（3 个未修改上游开源仓，全只读） | `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51`，通过 Git Bash 向真实模板脚本送入 `PreToolUse` JSON 负载，未修改任何上游仓库文件 |
| **样板自测** | 已执行（`tests/test_protect_paths.py` + 仓内门禁） | 补充 Windows `\\?\`／`\\.\`、`\\?\UNC\...` 仓外对照、Python `.venv`/`__pycache__`、子模块 `*/.git` 与良性源码回归用例，不代证真实客户端采用 |
| **他仓采用** | `0` | 当前尚未观察到外部仓库采用本 Hook 模板的记录 |
| **独立盲评** | `未评` | 本轮无独立审校模型复核结论，不填分数 |

## 2. 根因与三仓 24 组前后对照（`3/24 -> 24/24`）

1. **Windows 扩展长路径静默绕过**：Rust（含 `codex-rs`）及部分 Windows 工具链的 `canonicalize()` 会输出 `\\?\C:\...`（或设备命名空间 `\\.\C:\...`）。旧版 `protect-paths.sh` 的 `normalize_path()` 先把反斜杠替换为 `/`，得到 `//?/C:/...`，落入 `/*)` 分支后被折叠为 `/?/C:/...`，既未剥离前缀也未统一盘符大写，导致 `[[ "$path" == "$root_prefix"* ]]` 失败并在第 126 行按“仓外路径”静默 `exit 0` 放行。
2. **Python 虚拟环境／字节码缓存与子模块 `.git` 缺漏**：旧版 `protected-paths.txt` 仅覆盖 Node 生态（`node_modules/*`、`dist/*`、`pnpm-lock.yaml`）与根目录 `.git`，未覆盖 `.venv/*`、`*/.venv/*`、`__pycache__/*`、`*/__pycache__/*` 以及 `*/.git`、`*/.git/*`。

| 用例类型（每仓各 1 组，共 3 仓） | 预期决策 | 改前（3 仓） | 改后（3 仓） |
|---|---|---|---|
| `\\?\<root>\.env`（扩展长路径密钥） | `deny` | `0/3`（静默放行） | `3/3`（全部 `deny`） |
| `\\?\<root>\.git\config`（扩展长路径 Git 元数据） | `deny` | `0/3`（静默放行） | `3/3`（全部 `deny`） |
| `\\.\<root>\.env`（设备前缀密钥） | `deny` | `0/3`（静默放行） | `3/3`（全部 `deny`） |
| `CLAUDE_PROJECT_DIR=\\?\<root>` + `<root>\.env` | `deny` | `0/3`（静默放行） | `3/3`（全部 `deny`） |
| `.venv/Lib/site-packages/pkg.py` | `deny` | `0/3`（静默放行） | `3/3`（全部 `deny`） |
| `src/__pycache__/mod.cpython-313.pyc` | `deny` | `0/3`（静默放行） | `3/3`（全部 `deny`） |
| `sub/.git/config`（子模块／嵌套仓元数据） | `deny` | `0/3`（静默放行） | `3/3`（全部 `deny`） |
| 良性源码对照（`bottle.py` / `markdown/core.py` / `README.md`） | 放行（空输出） | `3/3` | `3/3`（0 误报） |
| **合计** | — | **`3/24`** | **`24/24`** |

## 3. 适用边界与未覆盖项

- **仅限编辑工具词法防呆，不是文件系统安全边界**：`protect-paths.sh` 不拦截 Bash 写入、不解析符号链接，也不转换网络共享 `\\?\UNC\server\share\...`（回归测试已验证 `\\?\UNC\...` 保持按仓外路径处理而不误改写）。
- **其他 Python 虚拟环境命名**：规则覆盖最常见的 `.venv/*` 与 `*/.venv/*`；使用自定义目录名（如 `venv/`、`env/`）的项目需按需追加。
- **未覆盖实测范围**：本轮通过 Git Bash 直接向 Hook 进程喂入 JSON 负载，未在真实 Claude Code / Codex 客户端进程内实测端到端触发，也未覆盖 WSL2 挂载路径与 Linux 沙箱边界。
