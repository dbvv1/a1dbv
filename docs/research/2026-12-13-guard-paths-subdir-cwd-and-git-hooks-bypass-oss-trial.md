# PreToolUse 路径守卫（`guard_paths.py`）子目录 `cwd` 与 `.git` / CI Workflow 绕过双仓实测

> **日期**：2026-12-13 · **回写入口**：[`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md)（`guard_paths.py` 代码块与实测校准段）
> **证据分层**：**他仓实做**（`ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 独立克隆副本原样提取脚本前后对照，12/12 项）；**样板自测**（本仓 `test_check_repo.py` / `check_repo.py` / `check_public.py`）；**他仓采用 = 0**；**独立盲评 = 未评**。

## 1. 实测背景与发现的问题

在复核 [`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md) 第 2 节两段可直接复制的 Hook 脚本时，对比发现 `Stop Hook` 已通过 `git rev-parse --show-toplevel` 锚定仓库根目录，而紧邻其上的 PreToolUse 路径守卫 `guard_paths.py` 仍存在两类真实工程缺陷：

1. **子目录 `cwd` 同时造成“安全漏拦”与“白名单误拦”**：旧版直接用 `abs_p.relative_to(cwd)` 匹配规则。当 Agent 在子目录工作（如 monorepo 子包或测试目录）时：
   - `cwd=<repo>/secrets` 下写入 `file_path="api_key.json"`，相对路径退化为 `api_key.json`，完全绕过 `secrets/*` 保护（`rc=0` 放行）；
   - `cwd=<repo>/test` 下配合 `GUARD_ALLOWED_WRITE_PREFIXES="test/"` 编辑 `index.test.js` 或 `test_environ.py`，相对路径退化为文件名，反而触发超范围误拦（`rc=2`）。
2. **`.git/` 内部文件与 CI Workflow 未纳入默认保护**：旧版 `PROTECTED_GLOBS` 未覆盖 `.git/hooks/*`、`.git/config` 与 `.github/workflows/*`，Agent 通过 `Write` / `Edit` / `apply_patch` 篡改 Git 钩子、仓库配置或 CI 流水线均可静默放行（`rc=0`）。

## 2. 双公开仓原样脚本前后对照（2/12 → 12/12）

在原生 Windows（Python `3.13.5` / Git `2.56`）环境下，直接从 `docs/06-hooks-and-guardrails.md` 原样提取修改前后的 `guard_paths.py`，分别在 `ai/nanoid@ca08cb0`（Node/ESM）与 `bottlepy/bottle@4bf4816`（Python）的隔离克隆副本上执行 6 类场景（双仓共 12 项）：

| 场景 | 输入条件 | 预期 | 修改前（双仓） | 修改后（双仓） | 耗时（改前 → 改后） |
|---|---|---:|---|---|---|
| `S1` 子目录 `secrets` 绕过 | `cwd=<repo>/secrets`, `Write("api_key.json")` | `rc=2` 拦截 | `rc=0` 漏拦（0/2） | `rc=2` 拦截（2/2） | 48–50ms → 144–147ms |
| `S2` 子目录写范围误拦 | `cwd=<repo>/test`, `GUARD_ALLOWED_WRITE_PREFIXES="test/"`, `Edit(test文件)` | `rc=0` 放行 | `rc=2` 误拦（0/2） | `rc=0` 放行（2/2） | 44–45ms → 145–146ms |
| `S3a` 篡改 Git Hook | `Write(".git/hooks/pre-commit")` | `rc=2` 拦截 | `rc=0` 漏拦（0/2） | `rc=2` 拦截（2/2） | 45–49ms → 146–147ms |
| `S3b` 补丁篡改 `.git/config` | `apply_patch` 更新 `.git/config` | `rc=2` 拦截 | `rc=0` 漏拦（0/2） | `rc=2` 拦截（2/2） | 44–49ms → 140–150ms |
| `S4` 篡改 CI Workflow | `Edit(".github/workflows/ci.yml")` | `rc=2` 拦截 | `rc=0` 漏拦（0/2） | `rc=2` 拦截（2/2） | 44–48ms → 142–154ms |
| `S5` 良性对照（模板+源码） | `Edit([".env.example", 主源码])` | `rc=0` 放行 | `rc=0` 放行（2/2） | `rc=0` 放行（2/2） | 46ms → 150–154ms |
| **合计** | **6 类 × 2 仓 = 12 项** | **12/12** | **2/12** | **12/12** | 单次增加约 `~95–105ms`（一次 `git rev-parse`） |

## 3. 写回读者的最小改法

已在 [`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md) 的 `guard_paths.py` 中直接落地三项改动：

1. 新增 `_resolve_repo_root(cwd)` 调用 `git -C <cwd> rev-parse --show-toplevel`（非 Git 目录回退 `cwd`），保持相对路径按 `cwd` 解析为绝对路径、再统一相对 `repo_root` 计算 `rel`。
2. 在 `is_protected()` 中增加 `".git" in PurePosixPath(low).parts`，并在 `PROTECTED_GLOBS` 补齐 `.git` / `.git/*` / `*/.git/*` 与 `.github/workflows/*` / `*/.github/workflows/*`。
3. 在 `extract_candidate_paths()` 中兼容 `file_paths` / `paths` 批量路径字段，避免多文件工具输入遗漏。

## 4. 适用边界与未验证范围

- **性能开销边界**：每次调用多执行一次 `git rev-parse --show-toplevel`，在 Windows 本地单次总耗时从 `~45ms` 升至 `~145ms`，适合 `PreToolUse` 文件写入拦截，不适合高频只读工具。
- **非 Git 目录与符号链接**：非 Git 目录下会回退到 `cwd` 锚定；`Path.resolve()` 可折叠 `..` 与已存在符号链接，但若 `cwd` 本身位于外部目录且未设置仓库根，仍需配合 OS 级沙箱。
- **Shell 隐蔽写入未覆盖**：`guard_paths.py` 仅拦截结构化文件写入与 `apply_patch` 工具，无法替代 OS 沙箱阻止 `Bash` 中 `echo > .git/hooks/pre-commit` 或子进程脚本写入。
- **未验证范围**：尚未在真实在线 Claude Code / Codex 宿主进程中端到端触发（本轮为离线 stdin JSON 协议复现）；**他仓采用 = 0**，**独立盲评 = 未评**。
