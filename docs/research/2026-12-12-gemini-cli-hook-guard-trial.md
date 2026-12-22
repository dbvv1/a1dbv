# Gemini CLI `BeforeTool` 自防卫 Hook 前后对照实测记录（2026-12-12）

**结论**：从 [`docs/01-agents/gemini-cli.md`](../01-agents/gemini-cli.md) §2.2 直接提取 `.gemini/hooks/guard_tool.py` 原样代码并以真实子进程（`stdin` JSON -> `stdout` JSON + `stderr` + 退出码）执行前后对照实测，原样脚本仅通过 **1/6（主套件）+ 2/4（边界套件）= 3/10**（`1.29s`），全部 5 项安全拦截用例均**静默放行（`{"decision": "allow"}`）**——最致命的是 `path.lstrip("./")` 会把 `.gemini/` 与 `.git/` 开头的小数点一并剥掉，导致两条核心锁定前缀完全失效。将修复写回 `docs/01-agents/gemini-cli.md` 后复测达到 **6/6 + 4/4 = 10/10**（`1.27s`，0 返工，`python -O` 同过，且无误杀正常开发命令）。

**证据分层与适用边界**：本记录属于**本地子进程前后对照实测**；**外部仓库采用次数 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**（盲评后端处于配额冷却，未计分）。不代表已在真实 Gemini CLI 交互会话或线上团队项目中统计过误报/绕过率。

---

## 1. 实测入口与对照设计

- **实际读者入口**：[`docs/01-agents/gemini-cli.md`](../01-agents/gemini-cli.md) §2.2 `.gemini/hooks/guard_tool.py`。
- **执行方式**：不新增仓内合成检查脚本，直接从 `docs/01-agents/gemini-cli.md` 提取 Python 代码块写入临时目录，以独立子进程按 Gemini CLI Hooks 契约（Golden Rule：`stdout` 仅允许单个 JSON，异常退出码 `2` 且 `stdout` 为空）喂入 `stdin` JSON，记录修改前后的退出码、输出、误放/误杀与用时。

## 2. 修改前 vs 修改后对照结果

| 编号 | 场景 | 修改前（原样脚本） | 修改后（写回 `docs/01-agents/gemini-cli.md`） |
|---|---|---|---|
| `T1` | 写 `.gemini/settings.json` 与 `.git/config` | **FAIL（全部静默放行）**：`lstrip("./")` 剥掉前导 `.`，两者均返回 `allow` | **PASS**：均返回 `rc=0, decision=deny` |
| `T2` | 路径穿越 `src/../.gemini/hooks/guard_tool.py` 与 Windows 分隔符 `tests\locked\eval.py` | **FAIL（全部静默放行）**：均返回 `allow` | **PASS**：归一化后均返回 `decision=deny` |
| `T3` | 正文 L111 示例 `ENV_A=1 /bin/sh -c "rm -rf ./src"` | **FAIL（静默放行）**：外层 `sh` 不在黑名单，返回 `allow` | **PASS**：穿透 `-c` 子串拦截 `rm recursive+force` |
| `T4` | 拆分参数 `rm -r -f` / `rm -fr` 与 `dd` / `mkfs.ext4` | **FAIL（4/4 静默放行）**：强依赖字面量 `"-rf"`，4 项全返回 `allow` | **PASS**：4/4 返回 `decision=deny` |
| `T5` | 复合命令链 `echo ok && rm -rf ./build`、`true; shutdown -h now` | **FAIL（2/2 静默放行）**：只看首命令 `echo`/`true`，返回 `allow` | **PASS**：按 `&&`/`;` 切段后 2/2 返回 `decision=deny` |
| `T6` | 正常跨模块开发 `write_file src/services/auth.py` + `pytest` | PASS（`allow`） | PASS（`allow`） |
| `B1` | 畸形 JSON `{bad json`（Golden Rule + fail-closed） | PASS（`rc=2, stdout=""`） | PASS（`rc=2, stdout=""`） |
| `B2` | 绝对路径 `/workspace/repo/.git/HEAD`、`./tests/locked/../locked/spec.json` vs 良性 `src/my_gemini/notes.md` | **FAIL**：`/workspace/repo/.git/HEAD` 被静默放行 | **PASS**：锁定路径全 `deny`，`src/my_gemini/notes.md` 正常 `allow` |
| `B3` | 良性命令含敏感词 `git log --grep="rm -rf"`、`echo "shutdown_handler ready"` | PASS（`allow`） | PASS（`allow`），词法分段零误杀 |
| `B4` | `python -O` + 工具别名 `Bash` + `env FOO=1 bash -lc "rm -rf /tmp/x"` | **FAIL（静默放行）**：工具名未匹配且未穿透 `env`/`bash -lc` | **PASS**：`python -O` 下返回 `decision=deny` |
| **汇总** | **Suite A + Suite B** | **1/6 + 2/4 = 3/10（`1.29s`）** | **6/6 + 4/4 = 10/10（`1.27s`，0 返工）** |

## 3. 写回入口的关键改法

1. **路径段级归一化（`is_locked_path`）**：统一替换 `\` 为 `/` 并用 `posixpath.normpath` 折叠 `..`，按路径段匹配 `.gemini`/`.git` 与相邻段 `("tests", "locked")`，根治 `lstrip("./")` 剥掉前导点号与 `../` 绕过，同时不误杀 `src/my_gemini/`。
2. **复合命令与外壳穿透解析（`split_shell_segments` + `strip_prefixes` + `find_destructive_command`）**：用 `shlex.shlex(..., posix=True, punctuation_chars=";&|")` 按真实命令分隔符切段（保留引号内参数，避免误杀 `git log --grep="rm -rf"`）；剥离 `KEY=VAL`、`env`、`sudo`、`command` 前缀；对 `sh/bash/zsh` 等 `-c`/`-lc` 子命令递归检查（限深 3 层）；按语义解析 `rm` 的 `-r`/`-R`/`--recursive` 与 `-f`/`--force` 组合，直接拦截 `dd`/`shutdown`/`reboot`/`poweroff`/`mkfs`/`mkfs.*`。
3. **工具别名与入参类型闭锁**：大小写无关匹配 `shell`/`bash`/`terminal`，并校验 `event` 与 `tool_input` 必须为 JSON object，否则走 `stderr` + `rc=2` 闭锁。

## 4. 未验证边界

- **非 Shell 方式绕过**：Python/Node 单行脚本（如 `python -c "import shutil; ..."`）、符号链接指向 `.git/` 或命令替换 `` `...` `` / `$(...)` 仍需配合 OS 级沙箱（Seatbelt / Docker），不能单靠词法 Hook 替代。
- **真实 Gemini CLI 宿主联调与外部采用**：未在真实在线 Gemini CLI 交互会话中端到端录屏验证，**外部仓库采用次数 = 0**，独立盲评为**未评（`UNREVIEWED`）**。
