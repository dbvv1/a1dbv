# Gemini CLI 与 Antigravity

> 评级：🧪 **有条件试用**（已有付费 API／Vertex AI／存量企业合同路径）；个人消费者新接入另评估 Antigravity CLI。历史范围见[研究记录](../research/2026-10-12-community-source-records.md#gemini-页历史页头)。

<a id="5-适用场景"></a>

## 30 秒结论

- **✅ 默认做法**：已有付费 `GEMINI_API_KEY`、Vertex AI 或存量企业合同且当前任务能跑通验收时，保留 **`@google/gemini-cli`（截至 2026-12-08 稳定版 `v0.73.0`）**；直接选用 **Gemini 4 Hydrogen／Neon／Carbon** 新三档模型，开启项目级 `.gemini/settings.json` 沙箱、受控 MCP 工具白名单与纯 JSON Hook 守卫，并用 `--output-format json` 接入确定性流水线。
- **⛔ 反模式与撤回条件**：严禁继续依赖已于 2026-06-18 停服的旧个人免费登录额度做团队预算，或在新脚本硬编码将于 **2026-12-15 下架重定向**的 `gemini-4-argon`；严禁对外部 MCP 服务盲设 `"trust": true` 或在 Hook 脚本 `stdout` 打印非 JSON 调试杂音（会导致解析失败并**默认降级放行 Allow**）。若迁往 Antigravity CLI 后丢失必需 Hook、MCP 结构化返回或中断续接能力，立即退回有效 API 路径。

| 当前场景与约束 | 2026-12 默认选择 | 验收标准与退回条件 |
|---|---|---|
| 付费 API / Vertex AI / 存量企业合同下的终端与 CI 任务 | 保留 **Gemini CLI `v0.73.0`** + `gemini-4-neon`（均衡）或 `gemini-4-carbon`（深推理） | 核 `/memory show` 指令装载、沙箱实际读写网边界与退出码（`0`/`1`/`42`/`53`）；未针对 Gemini 4 调优的场景不拿 CLI 表现代替模型上限 |
| 个人消费者账号新接入 Google 官方编码栈 | 👀 评估 **Antigravity CLI** 的订阅资格、模型适配与配置迁移 | 走完「配置导入 → Hook 触发落盘 → MCP 内容可见 → 跨会话续接」全链原任务；只导入成功不算迁移完成 |
| 需要脱离本机或关机后持续执行 | 部署在获准云端 Runner / 容器沙盒中跑无头模式 | 确认 `GEMINI_CLI_TRUST_WORKSPACE=true` 与凭据注入范围；Antigravity Remote Control 仍依赖宿主机开机在线 |

**依据**：[Gemini CLI 官方文档](https://geminicli.com/docs/)、[`google-gemini/gemini-cli` `v0.73.0` Releases](https://github.com/google-gemini/gemini-cli/releases)、[消费者过渡至 Antigravity 公告](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/)；核实 **2026-12-08**。

## 当前最高水平

**把真实运行证据接到改稿与门禁闭环，比单纯搬迁配置文件更决定成败。** Google Antigravity 团队 [10-13 生产复盘](https://www.antigravity.google/blog/gemini-4-argon-in-google-antigravity)展示了直接喂入 YouTube 生产性能 profile 定位瓶颈的证据驱动改稿；而社区开源项目 [`claude-mem` 的跨宿主迁移故障（#4057）](https://github.com/thedotmack/claude-mem/issues/4057)及 9–10 月连续补丁则揭示了典型陷阱——**配置文件语法合法、安装单测全绿，在真实宿主会话启动时仍因事件名与注入时机差异静默失效**。

**模型适配边界必须先核实再投入**：Gemini CLI 官方自稳定版 [`v0.68.0` README](https://github.com/google-gemini/gemini-cli/blob/5a5c7180ff3f0a02511f54b54db7f228d4982a30/README.md#L13-L25) 及文档顶栏明确声明，Gemini CLI 的旧执行循环尚未针对 Gemini 4 Neon／Argon 做专门提示与工具调优（官方推荐需要 Gemini 4 原生调优体验的用户评估 Antigravity）；同时[企业组织模型准入反馈（#30125）](https://github.com/google-gemini/gemini-cli/issues/30125)表明，付费 API／Vertex 合同有效不代表新模型已在所在组织策略下放行，切换前先跑单次连通与工具回读探针。

**依据**：[Antigravity 10-13 复盘](https://www.antigravity.google/blog/gemini-4-argon-in-google-antigravity)、[`v0.68.0` 固定 README](https://github.com/google-gemini/gemini-cli/blob/5a5c7180ff3f0a02511f54b54db7f228d4982a30/README.md#L13-L25)、[`#30125`](https://github.com/google-gemini/gemini-cli/issues/30125)、[`claude-mem #4057`](https://github.com/thedotmack/claude-mem/issues/4057)及[研究记录](../research/2026-10-12-community-source-records.md#p85gemini入口与迁移接收)；核实 2026-12-08。

<a id="1-基本情况"></a>

## 1. 基本情况与认证路径分流

Gemini CLI 以 Apache-2.0 协议开源（GitHub `109.8k`★），安装命令为 `npm install -g @google/gemini-cli`。截至 **2026-12-08**，最新稳定版为 **`v0.73.0`**（预览分支 `v0.74.0-preview.0` 已同步推进多阶段 Node 22 干净容器沙箱镜像瘦身 `#30601` 并默认剥离沙箱内全局 `npm`/`npx` `#30672`）。`v0.70`–`v0.73.0` 落地了多项关键安全与工程加固：
- **策略与 Hook 防绕过加固**：引入 `re2js` 线性时间正则引擎消除策略匹配 ReDoS；修复带前置环境变量赋值（如 `FOO=1 BAR=2 rm -rf ...`）的 Hook／策略命令名归一化（`#30448`）；补齐对 `sh -c`、命令替换等 shell 包装器的策略穿透检查（`#30451`）。
- **扩展与远程鉴权收紧**：扩展安装与升级强制展示完整权限与内容知情同意（`#30441`）；`a2a-server` 强制 Bearer Token 鉴权；修复 Windows `cmd.exe`／PowerShell 路径转义与异步解析故障（`#30334`、`#30390`），并为联网搜索增加硬超时与中止即停重试保护（`#30415`）。

**认证路径与模型换代核查表（动手前先对号入座）：**

| 认证／模型维度 | 2026-12 已核实契约 | 工程动作建议 |
|---|---|---|
| 个人 Google 账号登录（Code Assist for Individuals / Google One AI Pro & Ultra） | 自 **2026-06-18** 起在 Gemini CLI 停止服务（[消费者弃用公告](https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals)） | 个人订阅用户迁往 Antigravity CLI；切勿将其误读为整个 Gemini CLI 或 API Key 停服 |
| 付费 `GEMINI_API_KEY` / Vertex AI | 正常持续支持；免费层额度不按历史消费者活动页承诺 | 明确绑定计费项目配额；**避开将于 2026-12-15 下架并自动重定向至 `gemini-4-carbon`（`$4/$20`）的 `gemini-4-argon`**，显式指定 `gemini-4-hydrogen`（`$1.5/$7.5`）、`gemini-4-neon`（`$3/$15`）或 `gemini-4-carbon` |
| Code Assist Standard / Enterprise | 自 **2026-10-09** 起停止新购（[企业日落说明](https://docs.cloud.google.com/gemini/docs/codeassist/sunset)），存量合同期内继续支持 | 存量企业席位核对续约截止日与 Vertex 迁移窗口，无需因个人版停服仓促断流 |

**依据**：[`google-gemini/gemini-cli` Releases](https://github.com/google-gemini/gemini-cli/releases)、[Gemini CLI Changelogs](https://geminicli.com/docs/changelogs/)、[Gemini API 定价与弃用表](https://ai.google.dev/gemini-api/docs/pricing)；核实 2026-12-08。

## 2. `.gemini/settings.json` 实战配置、Hooks 协议与 MCP 白名单

### 2.1 七层配置优先级与生产级 `settings.json` 模板

[官方配置参考](https://geminicli.com/docs/reference/configuration/)规定配置按从低到高 7 层合并覆盖：① 应用硬编码默认值 → ② 系统默认文件（Linux `/etc/gemini-cli/system-defaults.json`、macOS `/Library/Application Support/GeminiCli/system-defaults.json`）→ ③ 用户全局 `~/.gemini/settings.json` → ④ **项目级 `.gemini/settings.json`** → ⑤ 系统强制覆盖 `/etc/gemini-cli/settings.json` → ⑥ `.env`／环境变量（注意项目 `.env` 会自动过滤 `DEBUG` 等干扰变量，而 `.gemini/.env` 不过滤）→ ⑦ 命令行启动参数。**特例**：Hooks 的优先顺序为「项目 `.gemini/settings.json` > 用户 `~/.gemini/settings.json` > 系统 `/etc/gemini-cli/settings.json` > 已安装扩展」。

以下为可直接放入项目根目录 `.gemini/settings.json` 的生产级最小权限配置（通过官方 Schema 校验）：

```json
{
  "$schema": "https://raw.githubusercontent.com/google-gemini/gemini-cli/main/schemas/settings.schema.json",
  "context": {
    "fileName": ["GEMINI.md", "AGENTS.md"]
  },
  "sandbox": true,
  "checkpointing": {
    "enabled": true
  },
  "advanced": {
    "excludedEnvVars": ["DEBUG", "DEBUG_MODE", "AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN"]
  },
  "mcpServers": {
    "repo-sqlite": {
      "command": "uvx",
      "args": ["mcp-server-sqlite", "--db-path", "./artifacts/metrics.db"],
      "cwd": ".",
      "timeout": 30000,
      "trust": false,
      "env": {
        "SQLITE_READONLY": "1",
        "APP_ENV": "${APP_ENV}"
      },
      "includeTools": ["read_query", "list_tables", "describe_table"],
      "excludeTools": ["write_query", "create_table", "drop_table"]
    }
  },
  "hooks": {
    "BeforeTool": [
      {
        "matcher": "run_shell_command|write_file|replace",
        "hooks": [
          {
            "name": "guard-sensitive-paths",
            "type": "command",
            "command": "python3 \"$GEMINI_PROJECT_DIR/.gemini/hooks/guard_tool.py\"",
            "timeout": 5000,
            "description": "拦截锁定目录写入与危险带前缀环境变量的破坏性 shell 命令"
          }
        ]
      }
    ]
  }
}
```

### 2.2 Hooks 十一类生命周期事件、Golden Rule 陷阱与前缀归一化

Gemini CLI 的 [Hooks 引擎](https://geminicli.com/docs/hooks/)在 Agent 循环内**同步阻塞执行**，共暴露 11 个挂载点：
- **会话与上下文级**（`matcher` 为**精确字符串**，如 `"startup"`、`"resume"`、`"clear"`）：`SessionStart`（仅建议型注入 `additionalContext`，不可阻断启动）、`SessionEnd`、`PreCompress`（压缩前保存关键状态）、`Notification`。
- **回合与模型请求级**：`BeforeAgent`（校验／增强用户提示，设 `decision: "deny"` 或退出码 `2` 中止回合且不入历史）、`AfterAgent`（检查最终产出决定重试或停机）、`BeforeModel`（可改写 `llm_request` 或直接注入合成 `llm_response` 跳过大模型调用）、`AfterModel`（脱敏响应）。
- **工具过滤与执行级**（`matcher` 为**正则表达式**，如 `"write_.*|replace"`）：`BeforeToolSelection`（动态裁剪候选工具表以省 token）、`BeforeTool`（校验参数、阻断高危调用）、`AfterTool`（执行后跑单测或隐藏敏感输出）。

**三条必须死守的 Hook 工程契约**：
1. **Golden Rule（stdout 零杂音铁律）**：Hook 通过 `stdin` 读 JSON、`stdout` 回传单个 JSON 对象。**只要 `stdout` 混入任何一行非 JSON 文本（如 shell 启动脚本里的 `echo`），解析即宣告失败，且 CLI 会默认降级为“放行（Allow）”并把整段输出当普通 `systemMessage`！** 所有调试日志必须重定向至 `stderr`（`>&2`）。
2. **退出码三态语义**：退出码 `0` 优先用于正常逻辑裁决（含返回 `{"decision": "deny", "reason": "..."}` 的显式业务拦截）；退出码 **`2`** 为最高优系统级紧急阻断（System Block），直接中止目标动作并以 `stderr` 作为拒绝原因；**其他非零退出码（如 `1` 或脚本崩溃）仅打印非致命 Warning 并按原参数继续放行**！
3. **环境变量前缀归一化与项目指纹**：攻击或误生成命令常写为 `ENV_A=1 /bin/sh -c "rm -rf ..."`，`v0.73.0`（`#30448`／`#30451`）已在内核策略层剥离前置赋值并穿透包装器，但自写 `BeforeTool` 脚本仍须解析完整命令串而非只切第一个空格词；此外项目级 Hook 变更命令或名称后（如 `git pull`），Gemini CLI 会校验指纹失效并重新弹出不可信脚本告警。

可落盘 `.gemini/hooks/guard_tool.py` 的最小自防卫脚本（异常时主动以退出码 `2` 闭锁，防非零退出码 `1` 漏放）：

```python
#!/usr/bin/env python3
"""Fail-closed BeforeTool hook for Gemini CLI v0.73.0+ (control plane, .env secrets, MultiEdit & shell guard)."""
from __future__ import annotations
import json, os, posixpath, re, shlex, sys, unicodedata

def _strict_json_loads(raw):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)
from pathlib import Path
import argparse

LOCKED_SEGMENTS = {".gemini", ".git", ".claude", ".codex", ".agents", ".kiro", ".hooks", ".cursor"}
LOCKED_PAIRS = {("tests", "locked"), (".github", "workflows"), (".vscode", "mcp.json")}
LOCKED_BASENAMES = {
  ".mcp.json", ".cursorrules", "guard_tool.py",
  "agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md",
  "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock",
  "bun.lockb", "uv.lock", "poetry.lock", "cargo.lock",
}
SAFE_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")
NULL_SINKS = {"/dev/null", "nul"}
OUT_REDIR_RE = re.compile(r"^(?:\d*|&)>>?$")
INLINE_OUT_REDIR_RE = re.compile(r"^(?:\d*|&)>>?(.+)$")
WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:[/\\]")
PATH_KEYS = ("file_path", "path", "filepath", "target_file", "target_path", "destination", "notebook_path")
SHELL_WRAPPERS = {"sh", "bash", "dash", "zsh", "ash", "ksh", "cmd", "pwsh", "powershell"}
INLINE_CODE_RUNNERS = {"python", "python3", "py", "node", "bun", "deno", "ruby", "perl"}
FILE_WRITE_PROGS = {"cp", "mv", "install", "tee", "ln", "mklink"}
GIT_READONLY_CONFIG_FLAGS = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--list", "-l"}
SHELL_TOOL_HINTS = ("shell", "bash", "terminal")
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*")
QUOTED_LITERAL_RE = re.compile(r"""['"]([^'"]+)['"]""")


def _fold(seg: str) -> str:
  return unicodedata.normalize("NFC", unicodedata.normalize("NFD", seg).casefold())


def _is_link_or_junction(p: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return p.is_symlink() or bool(is_junc and is_junc(p))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _has_link_ancestor(p: Path) -> bool:
  abs_p = Path(os.path.abspath(str(p)))
  for cand in (abs_p, abs_p.resolve(strict=False)):
    for anc in (cand, *cand.parents):
      if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
        continue
      if _is_link_or_junction(anc):
        return True
  return False


def _resolve_workspace_root(base_dir: Path) -> Path:
  cur = base_dir.resolve()
  for anc in (cur, *cur.parents):
    if (anc / ".git").exists() or (anc / "pnpm-workspace.yaml").is_file() or (anc / "turbo.json").is_file():
      return anc
  return cur


def _check_parts_locked(parts: list[str]) -> bool:
  if not parts:
    return False
  folded = [_fold(p) for p in parts if p and p != "."]
  if not folded:
    return False
  if any(p in LOCKED_SEGMENTS for p in folded):
    return True
  if any((folded[i], folded[i + 1]) in LOCKED_PAIRS for i in range(len(folded) - 1)):
    return True
  base = folded[-1]
  if base in LOCKED_BASENAMES:
    return True
  if base == ".env" or (base.startswith(".env.") and not base.endswith(SAFE_ENV_SUFFIXES)):
    return True
  return False


def is_locked_path(raw: str, base_dir: Path | None = None, enforce_containment: bool = False) -> bool:
  cleaned = raw.strip().strip("\"'")
  if not cleaned:
    return False
  low_clean = cleaned.replace("\\", "/").lower()
  if not enforce_containment and (low_clean in NULL_SINKS or low_clean.startswith(("&", "http://", "https://"))):
    return False
  norm = posixpath.normpath(cleaned.replace("\\", "/"))
  parts = [p for p in norm.split("/") if p and p != "."]
  if _check_parts_locked(parts):
    return True
  is_abs = Path(cleaned).is_absolute() or bool(WIN_DRIVE_RE.match(cleaned))
  if base_dir is None:
    return bool(enforce_containment and (is_abs or (".." in parts)))
  try:
    if _has_link_ancestor(base_dir):
      return True
    ws_root = _resolve_workspace_root(base_dir)
    if is_abs:
      cand = Path(cleaned)
      if _has_link_ancestor(cand):
        return True
    else:
      probe = base_dir
      for seg in parts:
        probe = probe.parent if seg == ".." else (probe / seg)
        if _is_link_or_junction(probe):
          target = probe.resolve()
          if not target.is_relative_to(ws_root) or _check_parts_locked(list(target.relative_to(ws_root).parts)):
            return True
      cand = base_dir / cleaned
    resolved = cand.resolve()
    if not resolved.is_relative_to(ws_root):
      if enforce_containment or (".." in parts):
        return True
      return False
    if _check_parts_locked(list(resolved.relative_to(ws_root).parts)):
      return True
  except OSError:
    return True
  return False


def iter_target_paths(args: dict) -> list[str]:
  found: list[str] = []
  for k in PATH_KEYS:
    val = args.get(k)
    if isinstance(val, str) and val.strip():
      found.append(val)
  paths_val = args.get("paths")
  if isinstance(paths_val, list):
    found.extend(x for x in paths_val if isinstance(x, str) and x.strip())
  for list_key in ("edits", "changes", "files"):
    items = args.get(list_key)
    if isinstance(items, list):
      for item in items:
        if isinstance(item, dict):
          found.extend(iter_target_paths(item))
        elif isinstance(item, str) and item.strip():
          found.append(item)
  return found


def split_shell_segments(cmd: str) -> list[list[str]]:
  lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()")
  lex.whitespace_split = True
  segments: list[list[str]] = []
  cur: list[str] = []
  for tok in lex:
    if set(tok) <= set(";&|()"):
      if cur:
        segments.append(cur)
        cur = []
    else:
      cur.append(tok)
  if cur:
    segments.append(cur)
  return segments


def strip_prefixes(tokens: list[str]) -> list[str]:
  idx = 0
  while idx < len(tokens):
    tok = tokens[idx]
    if ENV_ASSIGN_RE.match(tok):
      idx += 1
      continue
    base = tok.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
    if base in {"env", "sudo", "command"}:
      idx += 1
      while idx < len(tokens) and (tokens[idx].startswith("-") or ENV_ASSIGN_RE.match(tokens[idx])):
        idx += 1
      continue
    break
  return tokens[idx:]


def find_destructive_command(cmd: str, base_dir: Path | None = None, depth: int = 0) -> str | None:
  if depth > 3:
    return "nested shell wrapper depth exceeded"
  try:
    segs = split_shell_segments(cmd)
  except ValueError as exc:
    return f"unparseable shell syntax ({exc})"
  for seg in segs:
    core = strip_prefixes(seg)
    if not core:
      continue
    prog = core[0].rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
    if prog.endswith(".exe"):
      prog = prog[:-4]
    if prog in SHELL_WRAPPERS:
      for i, arg in enumerate(core[1:], start=1):
        low_a = arg.lower()
        if low_a == "--":
          break
        is_c = low_a in {"/c", "-command", "-c"} or (low_a.startswith("-") and not low_a.startswith("--") and "c" in low_a[1:])
        if is_c and i + 1 < len(core):
          inner_cmd = core[i + 1].replace("\\", "/") if prog in {"cmd", "pwsh", "powershell"} else core[i + 1]
          hit = find_destructive_command(inner_cmd, base_dir, depth + 1)
          if hit:
            return hit
    if prog in INLINE_CODE_RUNNERS:
      code_blobs: list[str] = []
      for i, arg in enumerate(core[1:], start=1):
        if arg in {"-c", "-e", "--eval"} and i + 1 < len(core):
          code_blobs.append(core[i + 1])
        elif arg.startswith("--eval="):
          code_blobs.append(arg.split("=", 1)[1])
      for blob in code_blobs:
        for lit in QUOTED_LITERAL_RE.findall(blob):
          low_l = lit.strip().replace("\\", "/").lower()
          if low_l in NULL_SINKS or low_l.startswith(("http://", "https://")):
            continue
          must_c = Path(lit).is_absolute() or bool(WIN_DRIVE_RE.match(lit)) or (".." in low_l.split("/"))
          if is_locked_path(lit, base_dir, enforce_containment=must_c):
            return f"inline script accesses locked or external path '{lit}'"
    if prog == "git":
      g_sub: str | None = None
      g_idx = 1
      while g_idx < len(core):
        gt = core[g_idx]
        if gt in {"-C", "--git-dir", "--work-tree", "--namespace"}:
          g_idx += 2
          continue
        if gt == "-c" and g_idx + 1 < len(core):
          ck = core[g_idx + 1].split("=", 1)[0].strip().lower()
          if ck in {"core.hookspath", "core.sshcommand", "core.fsmonitor"} or ck.startswith("alias."):
            return f"dangerous git -c override '{ck}'"
          g_idx += 2
          continue
        if gt.startswith("-"):
          g_idx += 1
          continue
        g_sub = gt.lower()
        break
      if g_sub == "config" and not any(a in GIT_READONLY_CONFIG_FLAGS for a in core[g_idx + 1:]):
        return f"mutating git config blocked: {cmd}"
    is_prose_echo = prog in {"echo", "printf"} and not any(">" in t for t in core[1:])
    is_file_writer = prog in FILE_WRITE_PROGS
    skip_next_msg = False
    next_is_out_redir = False
    for idx_t, tok in enumerate(core[1:], start=1):
      if skip_next_msg:
        skip_next_msg = False
        continue
      if prog == "git" and tok in {"-m", "--message"}:
        skip_next_msg = True
        continue
      if is_prose_echo:
        continue
      if OUT_REDIR_RE.match(tok):
        next_is_out_redir = True
        continue
      m_in_redir = INLINE_OUT_REDIR_RE.match(tok)
      is_out_redir = next_is_out_redir or bool(m_in_redir)
      next_is_out_redir = False
      redir_stripped = m_in_redir.group(1) if m_in_redir else re.sub(r"^(?:\d*>>?|\d*<<?)", "", tok)
      candidates = [redir_stripped] if redir_stripped else []
      if "=" in redir_stripped and not redir_stripped.startswith("="):
        candidates.append(redir_stripped.split("=", 1)[1])
      for cand in candidates:
        if not cand or cand.startswith("-"):
          continue
        low_cand = cand.strip().strip("\"'").replace("\\", "/").lower()
        must_contain = (is_out_redir or is_file_writer) and low_cand not in NULL_SINKS and not cand.startswith("&")
        if is_locked_path(cand, base_dir, enforce_containment=must_contain):
          return f"shell command touches locked path '{cand}'"
    if prog == "rm":
      has_r = has_f = False
      for arg in core[1:]:
        if arg == "--":
          break
        if arg in {"--recursive"}:
          has_r = True
        elif arg in {"--force"}:
          has_f = True
        elif arg.startswith("-") and not arg.startswith("--"):
          flags = set(arg[1:])
          has_r = has_r or bool(flags & {"r", "R"})
          has_f = has_f or ("f" in flags)
      if has_r and has_f:
        return f"rm recursive+force: {cmd}"
    if prog in {"dd", "shutdown", "reboot", "poweroff", "mkfs"} or prog.startswith("mkfs."):
      return f"destructive binary {prog}: {cmd}"
  return None


def _run_selftest() -> int:
  path_cases = [
    ("../../pnpm-lock.yaml", True),
    ("AGENTS.md", True),
    ("CLAUDE.md", True),
    ("GEMINI.md", True),
    ("uv.lock", True),
    (".mcp.json", True),
    (".kiro/hooks/g.json", True),
    (".env.example", False),
    ("src/main.ts", False),
  ]
  for p, exp in path_cases:
    if is_locked_path(p) != exp:
      sys.stderr.write(f"selftest path mismatch on {p}\n")
      return 1
  if not is_locked_path("../../../outside.py", enforce_containment=True):
    return 1
  if find_destructive_command('bash -c "cp a .env"') is None or find_destructive_command("tee AGENTS.md") is None:
    return 1
  if find_destructive_command('git commit -m "touch .env and AGENTS.md"') is not None:
    return 1
  print(json.dumps({"selftest": "passed", "cases": len(path_cases) + 3}))
  return 0


def main(argv: list[str] | None = None) -> int:
  args_list = sys.argv[1:] if argv is None else argv
  if args_list:
    ap = argparse.ArgumentParser(description="Gemini CLI BeforeTool path & shell guard.")
    ap.add_argument("--selftest", action="store_true", help="Run built-in deterministic self-tests.")
    ns = ap.parse_args(args_list)
    if ns.selftest:
      return _run_selftest()
    return 0
  try:
    raw = sys.stdin.buffer.read().decode("utf-8-sig")
    event = _strict_json_loads(raw)
    if not isinstance(event, dict):
      raise ValueError("hook stdin must be a JSON object")
    tool = str(event.get("tool_name", ""))
    args = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    if "tool_input" in event and event["tool_input"] is not None and not isinstance(event["tool_input"], dict):
      raise ValueError("tool_input must be a JSON object")
    base_str = str(event.get("cwd") or os.environ.get("GEMINI_PROJECT_DIR") or "")
    base_dir = Path(base_str) if base_str else Path.cwd()
    if _has_link_ancestor(base_dir):
      raise ValueError(f"workspace cwd traverses symlink or NTFS junction: {base_dir}")
    for path in iter_target_paths(args):
      if is_locked_path(path, base_dir, enforce_containment=True):
        json.dump({"decision": "deny", "reason": f"Locked or out-of-workspace path blocked: {path}"}, sys.stdout)
        return 0
    cmd = str(args.get("command") or args.get("cmd") or "")
    if cmd and (not tool or any(h in tool.lower() for h in SHELL_TOOL_HINTS)):
      hit = find_destructive_command(cmd, base_dir)
      if hit:
        json.dump({"decision": "deny", "reason": f"Destructive or locked command blocked: {hit}"}, sys.stdout)
        return 0
    json.dump({"decision": "allow"}, sys.stdout)
    return 0
  except Exception as exc:
    sys.stderr.write(f"guard_tool_fatal_block: {exc}\n")
    return 2  # Exit 2 forces critical System Block instead of non-fatal warning


if __name__ == "__main__":
  raise SystemExit(main())
```

### 2.3 MCP Server 信任边界与环境变量净化

在 [`mcpServers` 配置](https://geminicli.com/docs/tools/mcp-server/)（支持 `command` Stdio、`url` SSE、`httpUrl` Streamable HTTP）中：
- **严控 `trust` 与工具暴露面**：`trust` 默认为 `false`（每次工具调用走确认策略）；设为 `true` 将跳过该服务器全部确认提示（扩展清单 `gemini-extension.json` 内被强制禁止声明 `trust`）。务必配合 `includeTools` 白名单与 `excludeTools` 黑名单（**`excludeTools` 优先级高于 `includeTools`**）裁剪掉删库／写生产接口；子 Agent 还可在 Markdown frontmatter 中用 `mcp_repo-sqlite_*` 通配符做二次收窄。
- **环境净化与未信任工作区闭锁**：Gemini CLI 默认执行环境变量净化（Sanitization），**不会把宿主 Shell 的全量敏感环境变量传给扩展或 MCP 子进程**，仅保留 `HOME`、`PATH`、`TMPDIR` 等基础安全项及 `mcpServers.<name>.env`（或扩展 `settings[].envVar`）显式映射的变量。自 `v0.59.0+` 起，未通过目录信任的工作区一律采取 fail-closed 策略过滤项目级 `mcpServers`，并内置了 MCP OAuth 元数据发现阶段的 SSRF 拦截（`#29081`）。

**依据**：[Gemini CLI Hooks 文档](https://geminicli.com/docs/hooks/)、[Hooks Reference](https://github.com/google-gemini/gemini-cli/blob/main/docs/hooks/reference.md)、[MCP Server 配置规范](https://geminicli.com/docs/tools/mcp-server/)、[Extension Reference](https://geminicli.com/docs/extensions/reference/)、[BeforeTool Hook 实测](../research/2026-12-12-gemini-cli-hook-guard-trial.md)（原核实 2026-12-12）、[多端准入实测](../research/2026-12-17-multiclient-onboarding-hooks-and-governance-oss-trial.md)、[子包锁文件跨仓实测](../research/2026-12-18-agent-loop-ab-eval-hooks-and-cache-cost-oss-trial.md)与[多端越界与轨迹对账实测](../research/2026-12-18-multiclient-hook-containment-trace-cost-and-ab-eval-oss-trial.md)。

## 3. 沙箱模式对比、`GEMINI.md` 模块化加载与恢复边界

<a id="沙箱启用与隔离范围"></a>

### 3.1 沙箱启用与 macOS Seatbelt / Docker 容器深度对比

**🧪 默认安装下完整进程沙箱并未开启，自动批准开关也不提供任何 OS 层隔离；保护宿主机必须显式启用 `-s`／`"sandbox": true` 并核对环境变量覆盖。**

| 对比维度 | macOS Seatbelt（`sandbox-exec`） | 容器沙箱（Docker / Podman，`GEMINI_SANDBOX=docker`） |
|---|---|---|
| **隔离粒度与默认策略** | 宿主机进程级策略文件；默认 **`permissive-open`**（仅限制写入在项目及少数临时目录，但**允许广域读盘与出网**）；可选 `restrictive-open` 或 `strict-open` 收紧读盘；`v0.59+` 默认封锁容器 runtime socket 防借 Docker 逃逸（`#28935`） | 独立容器文件系统与网络空间，默认拉取官方 `gemini-cli-sandbox`（Node.js 22 干净运行时） |
| **全局工具链与依赖坑点** | 直接复用宿主机已安装的 Python、Rust、`npm`、`npx` 等编译链 | **默认沙箱镜像不含全局预装的 `npm` 或 `npx`**（`#30672` 进一步固化）；依赖 `npx` 启动的 Stdio MCP 或构建流需自建项目级沙箱 `Dockerfile` 显式安装 |
| **内置浏览器探针（`browser_agent`）** | 强制覆写为 `isolated` + `headless` 无头模式，规避 Seatbelt 对持久化 Chrome Profile 目录的写权限冲突 | 容器内无 Chrome，默认禁用；须在宿主机开 `google-chrome --remote-debugging-port=9222`，设 `sessionMode: "existing"`、`allowedDomains` 并以 `GEMINI_SANDBOX=docker SANDBOX_PORTS=9222 gemini` 转发（**端口 `9222` 当前硬编码不可改**） |
| **配置覆盖与信任边界** | 环境变量 `GEMINI_SANDBOX` 可覆盖命令行 `-s`，启动后须核实底栏沙箱指示；不可信目录阻止写 workspace 配置，但 user scope 仍需防越界修改 | 适合在 CI 或放开免审批波次时锁死整进程（含 Hook 与本地 MCP 子进程）；结合 [HarnessSecurity-Bench](https://arxiv.org/html/2610.07639v1) 实测，收紧 profile 后须同跑合法构建与越权负例，防安全策略把正常测试一并掐死 |

### 3.2 `GEMINI.md` 三层扫描与 `@file.md` 模块化导入

[上下文加载器](https://geminicli.com/docs/cli/gemini-md/)每轮都会把已装载的 `GEMINI.md` 全文拼入提示词前缀——写得越臃肿，常驻 token 税与注意力稀释越重：
1. **三层合并顺序**：① 全局 `~/.gemini/GEMINI.md` → ② 工作区祖先链（从当前目录向上扫描至 `.git` 根目录，按从顶向下顺序拼接）→ ③ **子目录 JIT 按需扫描**（当工具访问某子目录文件时，自动加载该路径至受信根之间的局部 `GEMINI.md`）。在 `settings.json` 设 `"context": { "fileName": ["GEMINI.md", "AGENTS.md"] }` 即可直接复用仓内共享的 `AGENTS.md`。
2. **`@path` 模块化导入（Memory Import Processor）**：支持在主 `GEMINI.md` 中用相对或绝对路径按模块拆分规范，避免维护千行单文件：

```markdown
# 项目核心工程约束
- 所有提交前必须通过 `python3 scripts/check_offline.py` 离线门禁。
@./docs/conventions/testing-gates.md
@./docs/conventions/security-redlines.md
```

3. **装载审计命令**：在交互会话中执行 `/memory show` 打印模型实际看到的完整拼接文本与来源分隔符，修改导入文件后执行 `/memory reload` 热刷新并检查底栏计数。

<a id="恢复范围"></a>

### 3.3 恢复范围与会话续接

| 恢复动作 | 入口命令 | 实际作用范围与踩坑边界 |
|---|---|---|
| 仅撤回内置编辑工具产生的改动 | `/rewind` | 只回退 CLI 编辑工具记录的文件修改，**不撤销 `run_shell_command` 脚本写入、外部 API 副作用或人工手改** |
| 恢复整个项目工作树快照 | `/restore`（需预先开启 `checkpointing.enabled`） | 直接改写实际项目工作树文件（含非 Agent 编辑的同路径变更）；混有人工未提交改动时务必先 `git stash` 或建分支 |
| 跨进程恢复最近会话 | `gemini -s --resume latest` | `v0.65.0+` 已修复恢复响应去重与取消工具记录；若中断发生在外部写操作途中，恢复前先按 [20 §9](../20-codex-long-horizon.md#9-超时后动作究竟发生了吗) 只读核对远端实际状态 |

**依据**：[Gemini CLI Configuration & Sandboxing](https://geminicli.com/docs/reference/configuration/)、[Subagents & Browser Sandbox](https://geminicli.com/docs/core/subagents/)、[`GEMINI.md` 官方指南](https://geminicli.com/docs/cli/gemini-md/)及本仓[沙箱与恢复源码核查](../research/2026-10-12-community-source-records.md#gemini沙箱启用与有效边界)；核实 2026-12-08。

## 4. 无头 JSON 流水线集成（Headless CI / 波次调用）

在 CI 或 [20 章波次运行器](../20-codex-long-horizon.md)中调用 Gemini CLI 时，通过 `-p`（`--prompt`）配合 `--output-format json`（单对象含 `response`、`stats`、`error`）或 `--output-format stream-json`（JSONL 流式事件：`init`、`message`、`tool_use`、`tool_result`、`error`、`result`）获取机器可解析回执，并**严格按官方四类专用退出码分流**（[Headless Reference](https://geminicli.com/docs/cli/headless/)）：
- `0`：正常完成（仍须校验下游测试门禁退出码与落盘原件，防后台尾窗截断导致 JSON 残缺，见本仓 [`gemini-background-output` 实验](../../experiments/gemini-background-output/README.md)）；
- `1`：API 调用失败或一般运行时错误（走有限退避或对账）；
- **`42`**：输入或 CLI 参数非法（立即终止流水线报配置错误，严禁重试）；
- **`53`**：达到最大轮数上限（Turn limit exceeded，触发波次拆分或熔断封存）。

```bash
#!/usr/bin/env bash
set -euo pipefail

OUT_JSON="$(mktemp)"
trap 'rm -f "$OUT_JSON"' EXIT
GEMINI_CMD="${GEMINI_BIN:-gemini}"

set +e
GEMINI_CLI_TRUST_WORKSPACE=true "$GEMINI_CMD" -s \
  -m gemini-4-neon \
  --output-format json \
  -p "修复失败的单元测试并运行 pytest -q，仅做最小代码变更" >"$OUT_JSON"
rc=$?
set -e

PY_BIN=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys" >/dev/null 2>&1; then
    PY_BIN="$cand"; break
  fi
done

case "$rc" in
  0)
    if [ -n "$PY_BIN" ]; then
      "$PY_BIN" - "$OUT_JSON" <<'PY'
import json, pathlib, sys
raw = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8-sig", errors="replace").strip()
if not raw:
    print("ERROR: 输出为空，疑似后台输出被截断", file=sys.stderr); sys.exit(65)
try:
    obj = json.loads(raw)
    if not isinstance(obj, dict) or obj.get("error") is not None or not str(obj.get("response") or "").strip():
        print("ERROR: 单对象 JSON 含 error 或空 response", file=sys.stderr); sys.exit(65)
    print(json.dumps({"tokens": obj.get("stats"), "summary": str(obj["response"])[:200]}, ensure_ascii=False))
except json.JSONDecodeError:
    events = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        try:
            events.append(json.loads(s))
        except json.JSONDecodeError:
            print("ERROR: JSON / stream-json 尾窗残缺或解析失败", file=sys.stderr); sys.exit(65)
    res_ev = [e for e in events if isinstance(e, dict) and e.get("type") == "result"]
    err_ev = [e for e in events if isinstance(e, dict) and (e.get("type") == "error" or e.get("error") is not None)]
    texts = [
        str(e.get("content") or e.get("response") or "")
        for e in events
        if isinstance(e, dict) and (
            e.get("role") in ("assistant", "model")
            or (e.get("type") == "result" and e.get("response"))
        )
    ]
    joined = "".join(texts).strip()
    last_res = res_ev[-1] if res_ev else {}
    if err_ev or not res_ev or last_res.get("is_error") is True or last_res.get("status") in ("error", "failed") or not joined:
        print("ERROR: stream-json 缺少成功 result 事件或助手正文为空", file=sys.stderr); sys.exit(65)
    print(json.dumps({"tokens": last_res.get("stats"), "summary": joined[:200]}, ensure_ascii=False))
PY
    elif command -v jq >/dev/null 2>&1; then
      jq -e '.error == null and (.response | length > 0)' "$OUT_JSON" >/dev/null || exit 65
      jq '{tokens: .stats, summary: (.response | .[0:200])}' "$OUT_JSON"
    else
      echo "ERROR: 需要 Python 3 或 jq 校验无头 JSON 回执" >&2; exit 2
    fi
    ;;
  42) echo "FATAL: 参数或提示输入非法 (exit 42)，停止重试" >&2; exit 42 ;;
  53) echo "HALTED: 触达轮数上限 (exit 53)，转入下一波次拆解" >&2; exit 53 ;;
  *)  echo "ERROR: 运行或 API 异常 (exit $rc)" >&2; exit "$rc" ;;
esac
```

## 5. Antigravity 迁移逐项验收表

个人用户或需 Gemini 4 原生桌面多任务体验迁往 [Antigravity CLI](https://antigravity.google/docs/cli/gcli-migration) 时，**配置导入成功绝不等于迁移完成**，必须按下方五项清单逐条实跑原任务验收：

| 迁移检查项 | 官方转换规则 | 必跑验收命令／判据（任一不过即暂停切换） |
|---|---|---|
| **1. 认证与 Keyring 凭据** | 导入向导将活动 OAuth token 迁入系统 Keyring；使用 API Key 须显式配置 `modelProvider`（仅留环境变量不生效） | 新开无缓存终端执行最小只读查询，核计费归属、目标 Gemini 4 型号响应与配额扣减正常 |
| **2. 项目 Skills 目录迁移** | 原 `.gemini/skills/` 调整至开放标准路径 `.agents/skills/` | 触发一项依赖仓内自定义 Skill 的任务，确认正文被实际按需读取而非仅列出名称 |
| **3. Hooks 触发与跨轮持久化** | 独立核对目标版本的事件名、配置文件位置与会话注入时机（吸取 [`claude-mem` `9e4f313a`](https://github.com/thedotmack/claude-mem/commit/9e4f313a89236f7fb593a639a77ee02e21e94469) 修会话开始注入的教训） | 故意构造一次违规写入触发阻断，再验证合法状态落盘后在**下一新开会话**能完整读回 |
| **4. MCP 返回内容可见性** | 迁移至独立 MCP 配置文件并转换远程端点字段 | 实调每个必需 MCP 工具并让模型复述返回字段；警惕桌面端 [#953](https://github.com/google-antigravity/antigravity-cli/issues/953) 曾复现的 `structured-only` 结果对模型不可见盲区（必要时保留 text 双轨返回） |
| **5. 远程控制（Remote Control）存续边界** | [Remote Control](https://antigravity.google/docs/remote-control) 仅提供远程交互附着，daemon 仍跑在原开发机上 | 测试断开浏览器／锁屏与合盖休眠：合盖关机后必须仍能跑的任务一律改放云端沙盒，不把浏览器可连误当成云托管 |

**依据**：[Antigravity 官方迁移指南](https://antigravity.google/docs/cli/gcli-migration)、[API Key 安装说明](https://antigravity.google/docs/cli/install/#using-a-gemini-api-key)、[Remote Control 文档](https://antigravity.google/docs/remote-control)、[`antigravity-cli #953`](https://github.com/google-antigravity/antigravity-cli/issues/953) 与 [`claude-mem` 修复提交](https://github.com/thedotmack/claude-mem/commit/9e4f313a89236f7fb593a639a77ee02e21e94469)；核实 2026-12-08。

## 来源

- [`google-gemini/gemini-cli` GitHub 仓库与 `v0.73.0` Releases](https://github.com/google-gemini/gemini-cli/releases)、[官方文档站](https://geminicli.com/docs/)
- [Configuration Reference](https://geminicli.com/docs/reference/configuration/)、[Hooks Guide](https://geminicli.com/docs/hooks/)、[MCP Server Reference](https://geminicli.com/docs/tools/mcp-server/)、[Headless Reference](https://geminicli.com/docs/cli/headless/)、[`GEMINI.md` Context Hierarchy](https://geminicli.com/docs/cli/gemini-md/)
- [消费者停服说明](https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals)、[企业 Code Assist 日落说明](https://docs.cloud.google.com/gemini/docs/codeassist/sunset)、[本仓接入与沙箱源码核查记录](../research/2026-10-12-community-source-records.md#gemini接入资格与-antigravity-迁移)
