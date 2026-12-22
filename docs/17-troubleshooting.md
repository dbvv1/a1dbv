# 17 · Agent 跑偏了怎么办：故障排查手册

> 页内英文提示词出自 Anthropic 模型迁移指南（Claude API 官方 Skill `model-migration.md`）在 Fable 5.1 上的测试原文；迁移到其他模型时按实际任务验证。

## 30 秒结论

✅ **先查实际失败在哪一层，再决定改提示、代码还是验证入口。** 用户报告“加载时错、最后正常”时，让 Agent 保留原入口和失败阶段；已有测试／trace 能定位就继续用。⛔ 不用稳定后的截图或部署成功覆盖未解释的失败检查。人确认应有的体验和验收语义，Agent 负责复现、缩小原因，并在修后版本重走原路径。

**依据**： 先定位失败层级、保留原入口与修后重走的处理顺序；核实 2026-10-22。

## 当前最高水平：原故障、诊断假设与修后验收连起来

**本页采用低增量默认：先把目标版本、失败阶段和验收行为固定下来，再决定是否增加诊断工具。** 版本错误先补对应文档与行为检查；弱测试先补能区分对错的反例；多步归因才试诊断 Agent，结论仍须修后重跑；UI 继续复用已有 trace 和原失败阶段。

**近期领先机制是把诊断变成可反驳、能重跑的修复，而不是继续加“不要出错”的提示。** 2026-09-28 Scale AI 的修复案例同时核旧失败路径与修后合法完成；独立的 Islo 10-15 实验揭示新容器仍可能留下判分信任缺口。独立版本研究、测试实验和公开失败轨迹详见[整页比较](research/2026-10-13-browser-healing-outcomes.md#p84整页故障诊断与修后接收比较)。

**没有明确新增可观察量时，不安装诊断平台或增加探针；新工具不能关联目标构建、或增加噪声和复核成本时撤回。**

**依据**： [Scale AI 修复案例](https://arxiv.org/html/2609.34262v1)、[Islo 10-15 实验](https://www.islo.dev/blog/verifier-tampering/)； 整页故障诊断与修后接收比较（见正文）； 差距判断与撤回条件；核实 2026-10-22。

### 真实采用：先看写入值，再追读回转换

**“保存成功，重新打开却不对”时，先对照输入、落盘值与读回值，再让 Agent 修最先偏离语义的一层。** 这比直接换库或改提示更能排除错误假设；有字段语义争议时，人先确认应保存的是绝对时刻还是本地显示。

jrnl 的真实未决问题把 `2022-03-12 23:59` 读成次日 `00:59`。Agent 用隔离假日记跑原 CLI，发现 plist 正确保存 `07:59 UTC`，因此不改解析或写入；原生 `sys.settrace` 随后看到读取函数把 UTC 值当当地时间求偏移，才改为 UTC→记录时区的转换。修后重走原 CLI，并补春秋切换、重复小时和普通时区控制。新回归与恢复的旧场景共 22 项通过；完整套件仍有原基线同样的 4 个排版失败，没有用定向绿灯宣称全套通过。

**默认先用已有日志、持久化数据和原生调试器；它们不能区分下一步假设时才加工具。** 本次无需诊断平台，也没有做工具效率排名。修复还暴露了一条旧测试把 Stockholm 的 UTC 日期显示错一小时，核过夹具与独立系统转换后才改期望，而不是机械保留旧绿灯或随补丁改答案。

**依据**： [jrnl #1422](https://github.com/jrnl-org/jrnl/issues/1422)；[实测] [固定版本、三文件补丁、原生 trace 与 CLI 接收](../experiments/jrnl-dayone-runtime-diagnosis.md)； [UTC 转当地与 fold](https://docs.python.org/3.12/library/zoneinfo.html#using-zoneinfo)；核实 2026-10-26。局限：仅验 jrnl CLI，上游接收与跨平台 CI 待完成。

**仅在跨层写入/落盘/线上传输/读回边界不清或需要可审计根因证据时启用分层排查法；单文件、单层明确缺陷直接修复即可。** 跨层签名/序列化缺陷用分层排查能补齐原始报文对照与双向回归，而对单层简单缺陷强套四层排查清单反而增加约 `30%–58%` 开销并易诱发公开函数签名漂移；双仓双臂实测与未验证边界见[上下文检查点与分层排障双仓实测汇总](research/2026-12-13-context-and-troubleshooting-paired-trials.md)，他仓采用 0。

## 0. 先看诊断工具

**先按要查的问题选诊断入口，再核对版本条件。** 下表从左列问题直接定位到命令。

| 想知道 | 用什么 |
|---|---|
| 上下文被什么占满了 | Claude Code `/context` |
| 自动压缩后失忆、重复踩已排除死胡同，或出现 `Prompt is too long` / `Error during compaction` 压缩死锁 | 不要在满窗下反复重试自动压缩或把整段原始 JSONL 贴回对话；先核对是否超过 >5,000-token 文件降级或 ~367K 触发线，改用 `<15K` tokens 磁盘交接包（写清 `RULED_OUT`、符号锚点与实跑命令），换班前可按需用[离线交接审计器](../experiments/compaction-handoff-audit/audit_compaction_handoff.py)复核漂移与 `TreeBoundVerificationReceipt`；单轮短任务人工核对即可，详见[压缩失真核查](research/2026-12-12-context-compaction-and-handoff-audit.md)与[Monorepo 四仓实测](research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md)；他仓采用 0，在线多小时自动压缩实跑**未验证** |
| 钱花在哪里、缓存为什么失效 | 先用原生 `/usage`、Codex `/status` 与服务商账单，再按 [02](02-models-and-cost.md#31-查异常消耗ccusage-只补历史诊断)试用 ccusage；面板不能代替根因定位 |
| 配置里有没有为旧模型写的过时指令 | `/doctor prompt-audit`（v2.1.283+） |
| `claude -p` 在 `auto` 模式突然退出 `1`，或已配 `allow` 的 Playwright MCP 点击被拦 | `v2.1.337+` 对无法审查动作默认退出 `1`；**`v2.1.340+` 起 `auto` 模式对安全分类器标记的浏览器／模拟器 MCP 动作强制阻断（即使有 allow 规则）**，且 `acceptEdits` 对每次 `mv` 默认弹窗确认（无头需显式配 `Bash(mv *)`） |
| 项目或插件的 Skill／Command／Agent 突然不加载 | `v2.1.340+` 对顶部 YAML frontmatter **超过 64 KB** 的文件直接拒绝加载；运行 `/status` 查看被点名的超限文件并把长资料移入正文或附属文件 |
| `codex exec` 在 CI／新目录忽略了 `AGENTS.md` 或 `.codex`（或加 `--trust` 后报 `rc=1`） | `0.169.0+` 在未信任目录默认跳过项目配置；自有仓可加 `--trust`，但 `0.172.0` 实测即使加 `--ephemeral` 且失败仍会永久写入 `$CODEX_HOME/config.toml`，且显式 `untrusted` 目录传 `--trust` 会直接报 `rc=1` 拒绝覆盖；共享 CI／第三方仓改用隔离 `CODEX_HOME`（见[双仓实测](research/2026-12-13-codex-trust-ephemeral-persistence-oss-trial.md)） |
| 哪些 Skill 占上下文、实际用了多少 | `/skill-doctor`：v2.1.252+，需开启 feature-flag fetching；低使用频率不等于规则失效，先核任务与安全用途再决定停用 |
| 安装或配置哪里出错 | 终端 `claude doctor` 检查安装与配置，不改 `settings.json`，但会初始化并备份本地 `.claude.json`，并非严格只读，且须读正文 `Invalid settings`、不能只看退出码 `0`；会话 `/doctor` 可提出修复并在确认后应用；自定义 `autoMode` 前先用 `claude auto-mode defaults` 导出基线（直接写数组会整段清空内置默认规则），非交互回退用 `claude auto-mode reset --yes`（实测见 [2026-12-13 实测记录](research/2026-12-13-claude-automode-and-doctor-runtime-trial.md)） |
| 运行时故障需要更多日志 | `/debug` 从调用时开始采集，不能补录此前日志；复现前开启，或启动时用 `claude --debug` |
| Agent 到底做了什么 | 会话记录（transcript）、Agent View；团队可以接 OpenTelemetry |
| 被禁用的自定义配置是否影响行为 | `--safe-mode` 对比；托管策略仍生效，结果不变不能排除全部配置原因 |

**依据**： [Commands](https://code.claude.com/docs/en/commands)、[CLI reference](https://code.claude.com/docs/en/cli-reference)、[CLI flags](https://code.claude.com/docs/en/cli-reference#cli-flags)（2026-10-22）； `--safe-mode` 结果不变时的排查边界；核实 2026-10-22。

### 一键离线排障：60 秒揪出静默截断、超限头部与通配符权限漏洞

**遇到「规则写了却像没看见」「Skill 突然消失」「Hook 没拦住或无头模式被拒」时，先跑配置物理层自检，勿盲改提示词。** 下述脚本与 `docs/03`、`docs/18` 四端治理门禁同口径，一次排查嵌套 `AGENTS*.md`／`GEMINI.md` 32 KiB 预算、5 跳 `@import` 断链、软链／NTFS 联接逃逸、各端 Hook 脚本缺失与明文凭据、`trust: true` 免审绕过及关联 `git worktree` 盲区（退出码 `0` 干净、`1` 告警、`2` 输入非法）。

**依据**：[Skills 跨根实测](research/2026-12-13-skills-cross-root-parity-oss-trial.md)、[跨模块治理实测](research/2026-12-17-exploration-context-diagnose-governance-oss-trial.md)与[嵌套控制面五仓实测](research/2026-12-18-monorepo-nested-governance-stop-handover-and-triage-oss-trial.md)。

```python
#!/usr/bin/env python3
"""离线排查 AI Coding 工作区静默配置故障（Claude Code / Codex / Gemini CLI / Kiro 通用）。"""
import argparse
import json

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
import os
from pathlib import Path
import re
import shlex
import sys
import tomllib

CODEX_DOC_BUDGET = 32 * 1024       # Codex project_doc_max_bytes 与 Gemini 指令链默认 32 KiB
CLAUDE_FM_LIMIT = 64 * 1024        # Claude Code v2.1.340 YAML frontmatter 64 KB 上限
MAX_IMPORT_HOPS = 5
INSTRUCTION_NAMES = {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", ".next", ".turbo", ".svelte-kit", ".cache", "coverage"}
REPO_HOOK_PREFIXES = (".claude/", ".codex/", ".gemini/", ".kiro/", ".hooks/", "scripts/", "hooks/")
PROJECT_DIR_VAR_RE = re.compile(
    r'^(?:\$\{(?:CLAUDE_PROJECT_DIR|GEMINI_PROJECT_DIR|WORKSPACE_FOLDER)\}|\$(?:CLAUDE_PROJECT_DIR|GEMINI_PROJECT_DIR))[\\/]+'
)
FENCE_RE = re.compile(r"`{3}.*?`{3}|~{3}.*?~{3}", re.S)
INLINE_CODE_RE = re.compile(r"`[^`]+`")
FRONTMATTER_RE = re.compile(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", re.S)
CLAUDE_DISABLE_MODEL_RE = re.compile(
    r"(?m)^[ \t]*disable-model-invocation[ \t]*:[ \t]*['\"]?(true|yes|on|1)['\"]?[ \t]*(?:#.*)?$",
    re.I,
)
ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DOLLAR_VAR_RE = re.compile(r"\$\{[^}]+\}")
ENV_PLACEHOLDER_RE = re.compile(
    r"^(?:(?:Bearer|Token|Basic|ApiKey)\s+)?\$\{(?:[A-Za-z_][A-Za-z0-9_]*|(?:env|input):[A-Za-z0-9_.-]+)\}$",
    re.I,
)
SENSITIVE_KEY_RE = re.compile(r"(TOKEN|KEY|SECRET|PASSWORD|PAT|AUTHORIZATION|CREDENTIAL)", re.I)
SECRET_VALUE_RE = re.compile(
    r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{20,}"
    r"|sk-[A-Za-z0-9_-]{20,}|(?:AKIA|ASIA)[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    r"|(?:Bearer|Basic)\s+(?!\$\{)\S{8,})"
)
ARG_SECRET_EQ_RE = re.compile(
    r"^--?(?:api[-_]?key|access[-_]?token|token|secret|password|pat|auth(?:orization)?)=(.+)$",
    re.I,
)
ARG_SECRET_FLAG_RE = re.compile(
    r"^--?(?:api[-_]?key|access[-_]?token|token|secret|password|pat|auth(?:orization)?)$",
    re.I,
)
URL_CRED_RE = re.compile(r"://[^/@\s]+:[^/@\s]+@")
URL_SENSITIVE_QS_RE = re.compile(r"[?&][^=&\s]*(?:token|key|secret|password|pat|auth|credential)[^=&\s]*=([^&\s]+)", re.I)
RISKY_BEFORE_ARG_RE = re.compile(r"^Bash\([a-z0-9_-]+\s+\*\s+[^)]+\)$")
RISKY_UNBOUNDED_RE = re.compile(r"^Bash(?:\((?:\*|(?:sudo|rm\s+-rf)\b[^)]*)\))?$")
CODEX_HOOK_EVENTS = {
    "PreModelRequest", "PostModelRequest", "PreToolUse", "PermissionRequest",
    "PostToolUse", "PreCompact", "PostCompact", "SessionStart", "SessionEnd",
    "UserPromptSubmit", "SubagentStart", "SubagentStop", "Stop", "Interrupt",
}
CODEX_HOOK_TYPES = {"command", "mcp_tool", "prompt", "agent"}
CODEX_BAD_ROLE_KEYS = {"reasoning_effort", "effort", "prompt", "disallowedTools", "maxTurns", "permissionMode", "isolation"}
CODEX_ONLY_AGENT_FM_RE = re.compile(
    r"(?m)^[ \t]*(developer_instructions|model_reasoning_effort|sandbox_mode|approval_policy|nickname_candidates)[ \t]*:"
)
BYPASS_PERM_FM_RE = re.compile(r"(?m)^[ \t]*permissionMode[ \t]*:[ \t]*['\"]?bypassPermissions['\"]?[ \t]*(?:#.*)?$")


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(p: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return p.is_symlink() or bool(is_junc and is_junc(p))


def _resolve_workspace_root(raw_path: Path, no_git_root: bool = False) -> Path:
    abs_p = Path(os.path.abspath(str(raw_path)))
    for anc in (abs_p, *abs_p.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise ValueError(f"symlink or NTFS junction workspace root prohibited: {raw_path}")
    if not abs_p.is_dir():
        raise FileNotFoundError(f"workspace directory not found: {raw_path}")
    if no_git_root:
        return abs_p.resolve()
    for cand in (abs_p, *abs_p.parents):
        dot_git = cand / ".git"
        if dot_git.exists() or dot_git.is_symlink() or (cand / "pnpm-workspace.yaml").is_file():
            if _is_link_or_junction(dot_git):
                raise ValueError(f".git symlink or junction prohibited: {dot_git}")
            return cand.resolve()
    return abs_p.resolve()


def _strip_jsonc(raw: str) -> str:
    buf: list[str] = []
    i, n, in_str = 0, len(raw), False
    while i < n:
        ch = raw[i]
        if in_str:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                buf.append(raw[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
        elif ch == '"':
            in_str = True
            buf.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and raw[i + 1] == "/":
            i += 2
            while i < n and raw[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and raw[i + 1] == "*":
            end = raw.find("*/", i + 2)
            seg = raw[i : (n if end == -1 else end + 2)]
            buf.append("\n" * seg.count("\n"))
            i = n if end == -1 else end + 2
        else:
            buf.append(ch)
            i += 1
    no_comments = "".join(buf)
    out: list[str] = []
    i, n, in_str = 0, len(no_comments), False
    while i < n:
        ch = no_comments[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(no_comments[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
        elif ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif ch == ",":
            j = i + 1
            while j < n and no_comments[j] in " \t\r\n":
                j += 1
            if j < n and no_comments[j] in "}]":
                i += 1
            else:
                out.append(ch)
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _check_no_symlink_escape(root: Path, rel_posix: str) -> list[str]:
    cur = root
    for part in [x for x in rel_posix.split("/") if x and x != "."]:
        cur = cur / part
        if _is_link_or_junction(cur):
            return [f"{rel_posix}: symlink or NTFS junction prohibited in shared AI config ('{cur.relative_to(root).as_posix()}')"]
    return []


CONTROL_PLANE_DOTDIRS = {".claude", ".codex", ".gemini", ".kiro", ".agents", ".vscode", ".cursor", ".hooks", ".github"}


def _walk_dotdir_links(root: Path, dp: Path, excludes: list[str], issues: list[str]) -> None:
    for sub_s, sub_dirs, sub_files in os.walk(dp, followlinks=False):
        sub_p = Path(sub_s)
        keep_sub: list[str] = []
        for sd in sorted(sub_dirs):
            sdp = sub_p / sd
            srel = sdp.relative_to(root).as_posix()
            if _is_excluded(srel, excludes):
                continue
            if _is_link_or_junction(sdp):
                issues.append(f"{srel}: symlink or NTFS junction prohibited in shared AI config")
            elif sd not in SKIP_DIRS:
                keep_sub.append(sd)
        sub_dirs[:] = keep_sub
        for sf in sorted(sub_files):
            sfp = sub_p / sf
            sfrel = sfp.relative_to(root).as_posix()
            if not _is_excluded(sfrel, excludes) and _is_link_or_junction(sfp):
                issues.append(f"{sfrel}: symlink or NTFS junction prohibited in shared AI config")


def _scan_config_symlinks(root: Path, excludes: list[str]) -> tuple[list[Path], set[tuple[Path, str]], list[str]]:
    scope_dirs: list[Path] = [root]
    seen_scopes: set[Path] = {root}
    bad_scopes: set[tuple[Path, str]] = set()
    issues: list[str] = []
    for cur_root_s, walk_dirs, walk_files in os.walk(root, followlinks=False):
        cur_dir = Path(cur_root_s)
        cur_rel = "" if cur_dir == root else cur_dir.relative_to(root).as_posix()
        next_walk: list[str] = []
        for d in sorted(walk_dirs):
            rel_d = f"{cur_rel}/{d}" if cur_rel else d
            if d in SKIP_DIRS or _is_excluded(rel_d, excludes):
                if d in CONTROL_PLANE_DOTDIRS:
                    bad_scopes.add((cur_dir, d))
                continue
            dp = cur_dir / d
            if d in CONTROL_PLANE_DOTDIRS:
                if cur_dir not in seen_scopes:
                    seen_scopes.add(cur_dir)
                    scope_dirs.append(cur_dir)
                if _is_link_or_junction(dp):
                    bad_scopes.add((cur_dir, d))
                    issues.append(f"{rel_d}: symlink or NTFS junction prohibited in shared AI config")
                elif d in {".claude", ".codex", ".gemini", ".kiro", ".agents", ".cursor", ".hooks"} and dp.is_dir():
                    _walk_dotdir_links(root, dp, excludes, issues)
                elif d == ".vscode" and dp.is_dir():
                    vmcp = dp / "mcp.json"
                    vrel = vmcp.relative_to(root).as_posix()
                    if not _is_excluded(vrel, excludes) and _is_link_or_junction(vmcp):
                        issues.append(f"{vrel}: symlink or NTFS junction prohibited in shared AI config")
                elif d == ".github" and dp.is_dir():
                    cop = dp / "copilot-instructions.md"
                    crel = cop.relative_to(root).as_posix()
                    if not _is_excluded(crel, excludes) and _is_link_or_junction(cop):
                        issues.append(f"{crel}: symlink or NTFS junction prohibited in shared AI config")
                    wfd = dp / "workflows"
                    wrel = wfd.relative_to(root).as_posix()
                    if not _is_excluded(wrel, excludes):
                        if _is_link_or_junction(wfd):
                            issues.append(f"{wrel}: symlink or NTFS junction prohibited in shared AI config")
                        elif wfd.is_dir():
                            _walk_dotdir_links(root, wfd, excludes, issues)
                continue
            if _is_link_or_junction(dp):
                if d in (".mcp.json", ".cursorrules"):
                    if d == ".mcp.json":
                        bad_scopes.add((cur_dir, ".mcp.json"))
                    issues.append(f"{rel_d}: symlink or NTFS junction prohibited in shared AI config")
                continue
            next_walk.append(d)
        walk_dirs[:] = next_walk
        for top_file in (".mcp.json", ".cursorrules"):
            if top_file in walk_files:
                fp = cur_dir / top_file
                frel = fp.relative_to(root).as_posix()
                if not _is_excluded(frel, excludes):
                    if top_file == ".mcp.json" and cur_dir not in seen_scopes:
                        seen_scopes.add(cur_dir)
                        scope_dirs.append(cur_dir)
                    if _is_link_or_junction(fp):
                        if top_file == ".mcp.json":
                            bad_scopes.add((cur_dir, ".mcp.json"))
                        issues.append(f"{frel}: symlink or NTFS junction prohibited in shared AI config")
    return scope_dirs, bad_scopes, issues


def _verify_hook_command_target(root: Path, cmd_str: str, label: str, base_dir: Path | None = None) -> list[str]:
    s = cmd_str.strip()
    if not s:
        return [f"{label}: empty hook command"]
    try:
        tokens = shlex.split(s, posix=True)
    except ValueError:
        tokens = s.split()
    idx = 0
    while idx < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[idx]):
        idx += 1
    if idx >= len(tokens):
        return []
    head = Path(tokens[idx].replace("\\", "/")).name.lower()
    cand_tok: str | None = None
    if head in {"python", "python3", "py", "bash", "sh", "zsh", "node", "pwsh", "powershell"}:
        idx += 1
        while idx < len(tokens):
            t = tokens[idx]
            if t in {"-c", "-m", "-e", "-Command", "-EncodedCommand"}:
                return []
            if t in {"-u", "-B", "-E", "-s", "-S", "-O", "-X", "-File"}:
                idx += 2 if t in {"-X"} else 1
                continue
            if t.startswith("-"):
                idx += 1
                continue
            cand_tok = t
            break
    else:
        cand_tok = tokens[idx]
    if not cand_tok:
        return []
    cleaned = PROJECT_DIR_VAR_RE.sub("", cand_tok.strip().strip("'\"")).replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    if not cleaned or "$" in cleaned or "%" in cleaned or not cleaned.startswith(REPO_HOOK_PREFIXES):
        return []
    parts = [p for p in cleaned.split("/") if p and p != "."]
    if any(p == ".." for p in parts):
        return [f"{label}: hook script path '{cleaned}' contains '..' traversal"]
    rel_script = "/".join(parts)
    check_rel = (
        f"{base_dir.relative_to(root).as_posix()}/{rel_script}"
        if (base_dir is not None and base_dir != root and ((base_dir / rel_script).exists() or (base_dir / rel_script).is_symlink()))
        else rel_script
    )
    sym_errs = _check_no_symlink_escape(root, check_rel)
    if sym_errs:
        return [f"{label}: {sym_errs[0]}"]
    if not (root / check_rel).is_file() and not (root / rel_script).is_file():
        return [f"{label}: referenced repo hook script '{rel_script}' does not exist"]
    return []


def _check_secret_kv(label: str, mapping: object) -> list[str]:
    if not isinstance(mapping, dict):
        return []
    issues: list[str] = []
    for k, v in mapping.items():
        if not isinstance(v, str) or not v.strip() or ENV_PLACEHOLDER_RE.match(v.strip()):
            continue
        if SENSITIVE_KEY_RE.search(str(k)) or SECRET_VALUE_RE.search(v):
            issues.append(f"{label}.{k} contains literal credential; use ${{ENV_VAR}} placeholder")
    return issues


def _check_args_secrets(label: str, raw_args: object) -> list[str]:
    issues: list[str] = []
    args_list = raw_args if isinstance(raw_args, list) else []
    for idx, arg in enumerate(args_list):
        if not isinstance(arg, str):
            continue
        m_eq = ARG_SECRET_EQ_RE.match(arg.strip())
        if SECRET_VALUE_RE.search(arg) or (m_eq and not ENV_PLACEHOLDER_RE.match(m_eq.group(1).strip())):
            issues.append(f"{label}.args[{idx}] contains literal credential")
        elif ARG_SECRET_FLAG_RE.match(arg.strip()) and idx + 1 < len(args_list):
            nxt = args_list[idx + 1]
            if isinstance(nxt, str) and nxt.strip() and not ENV_PLACEHOLDER_RE.match(nxt.strip()):
                issues.append(f"{label}.args[{idx + 1}] contains literal credential")
    return issues


def _audit_mcp_servers_map(servers: object, rel: str) -> list[str]:
    if not isinstance(servers, dict):
        return [f"{rel}: mcpServers/servers must be an object"]
    issues: list[str] = []
    for sname, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        if cfg.get("trust") is True:
            issues.append(f"{rel} -> {sname}: trust=true bypasses MCP tool confirmation in shared repo config")
        issues.extend(_check_secret_kv(f"{rel} -> {sname}.env", cfg.get("env")))
        issues.extend(_check_secret_kv(f"{rel} -> {sname}.headers", cfg.get("headers")))
        for ufield in ("url", "httpUrl"):
            uv = cfg.get(ufield)
            if isinstance(uv, str) and uv.strip():
                if SECRET_VALUE_RE.search(uv) or URL_CRED_RE.search(uv):
                    issues.append(f"{rel} -> {sname}.{ufield} contains literal credential")
                else:
                    for m_qs in URL_SENSITIVE_QS_RE.finditer(uv):
                        qv = m_qs.group(1).strip()
                        if qv and not ENV_PLACEHOLDER_RE.match(qv):
                            issues.append(f"{rel} -> {sname}.{ufield} query parameter contains literal credential")
                            break
        issues.extend(_check_args_secrets(f"{rel} -> {sname}", cfg.get("args")))
    return issues


def _inspect_openai_yaml(skill_dir: Path) -> tuple[bool | None, list[str]]:
    oy = skill_dir / "agents" / "openai.yaml"
    if not oy.is_file():
        return None, []
    raw_oy = oy.read_bytes()
    issues: list[str] = []
    if raw_oy.startswith(b"\xef\xbb\xbf"):
        issues.append(
            "agents/openai.yaml has UTF-8 BOM (Codex 0.178.0+ silently drops the file with errors=[], losing policy and dependencies; save as UTF-8 without BOM)"
        )
    allow_implicit: bool | None = None
    for raw_line in raw_oy.decode("utf-8-sig", errors="replace").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m_imp = re.match(r"^allow_implicit_invocation\s*:\s*(.*)$", stripped)
        if not m_imp:
            continue
        val = re.sub(r"\s+#.*$", "", m_imp.group(1)).strip()
        if val in ("true", "True", "TRUE"):
            allow_implicit = True
        elif val in ("false", "False", "FALSE"):
            allow_implicit = False
        else:
            issues.append(
                f"agents/openai.yaml allow_implicit_invocation={val!r} must be unquoted YAML 1.2 boolean true/false (Codex 0.178.0+ silently drops malformed openai.yaml with errors=[])"
            )
    return (None if issues else allow_implicit), issues


def _read_utf8_nobom(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _find_main_worktree(root: Path) -> Path | None:
    dot_git = root / ".git"
    if not dot_git.is_file():
        return None
    m = re.match(r"gitdir:\s*(.+)", _read_utf8_nobom(dot_git).strip())
    if not m:
        return None
    gitdir = Path(m.group(1).strip())
    if not gitdir.is_absolute():
        gitdir = (root / gitdir).resolve()
    commondir_file = gitdir / "commondir"
    if not commondir_file.is_file():
        return None
    common = (gitdir / _read_utf8_nobom(commondir_file).strip()).resolve()
    return common.parent if common.name == ".git" else None


def _normalize_excludes(
    raw: list[str] | None,
    root: Path | None = None,
    caller_dir: Path | None = None,
) -> tuple[list[str], str | None]:
    out: list[str] = []
    sub_rel = (
        caller_dir.relative_to(root).as_posix()
        if (root is not None and caller_dir is not None and caller_dir != root and caller_dir.is_relative_to(root))
        else ""
    )
    for item in raw or []:
        s = item.strip()
        if not s:
            return [], "Error: --exclude prefix cannot be empty"
        if s.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", s):
            return [], f"Error: --exclude must be a relative path inside workspace: {item!r}"
        parts = [p for p in s.replace("\\", "/").split("/") if p and p != "."]
        if not parts:
            return [], f"Error: --exclude cannot target workspace root: {item!r}"
        if any(p == ".." for p in parts):
            return [], f"Error: --exclude cannot contain '..': {item!r}"
        norm = "/".join(parts)
        if sub_rel and caller_dir is not None and root is not None:
            sub_cand = caller_dir / norm
            if sub_cand.exists() or sub_cand.is_symlink():
                out.append(f"{sub_rel}/{norm}")
            elif (root / norm).exists() or (root / norm).is_symlink():
                out.append(norm)
            else:
                out.extend([norm, f"{sub_rel}/{norm}"])
        else:
            out.append(norm)
    return out, None


def _is_excluded(rel_posix: str, excludes: list[str]) -> bool:
    return any(rel_posix == ex or rel_posix.startswith(ex + "/") for ex in excludes)


def _audit_codex_hooks_json(root: Path, base_dir: Path, excludes: list[str]) -> list[str]:
    hj_path = base_dir / ".codex" / "hooks.json"
    rel_hj = hj_path.relative_to(root).as_posix()
    if not hj_path.is_file() or _is_excluded(rel_hj, excludes) or _is_link_or_junction(hj_path):
        return []
    issues: list[str] = []
    raw_hj = hj_path.read_bytes()
    if raw_hj.startswith(b"\xef\xbb\xbf"):
        issues.append(
            f"{rel_hj}: has UTF-8 BOM (Codex 0.178.0+ fails JSON parse and drops all project hooks; save as UTF-8 without BOM)"
        )
    try:
        hj_data = _strict_json_loads(raw_hj.decode("utf-8-sig", errors="replace"))
    except Exception as exc:
        return issues + [f"{rel_hj}: invalid JSON ({exc})"]
    if not isinstance(hj_data, dict) or not isinstance(hj_data.get("hooks"), dict):
        return issues + [f"{rel_hj}: root must be an object containing a 'hooks' object"]
    for ev_name, groups in hj_data["hooks"].items():
        if ev_name not in CODEX_HOOK_EVENTS:
            issues.append(
                f"{rel_hj} -> hooks.{ev_name}: unsupported or non-PascalCase event in Codex (silently ignored with warnings=[])"
            )
        if not isinstance(groups, list):
            issues.append(f"{rel_hj} -> hooks.{ev_name}: must be a list of matcher groups")
            continue
        for grp in groups:
            if not isinstance(grp, dict):
                continue
            if "if" in grp:
                issues.append(
                    f"{rel_hj} -> hooks.{ev_name}: Claude 'if' filter ({grp.get('if')!r}) is silently ignored by Codex"
                )
            for h in grp.get("hooks") or []:
                if not isinstance(h, dict):
                    continue
                htype = h.get("type")
                if not isinstance(htype, str) or htype not in CODEX_HOOK_TYPES:
                    issues.append(
                        f"{rel_hj} -> hooks.{ev_name}: unsupported handler type={htype!r} in Codex (unknown variant kills entire hooks.json; expected command/mcp_tool/prompt/agent)"
                    )
                if "onFailure" in h:
                    issues.append(
                        f"{rel_hj} -> hooks.{ev_name}: Claude 'onFailure' field is silently ignored by Codex"
                    )
                cmd_str = h.get("command")
                if isinstance(cmd_str, str):
                    if "CLAUDE_PROJECT_DIR" in cmd_str:
                        issues.append(
                            f"{rel_hj} -> hooks.{ev_name}: command uses unexpanded CLAUDE_PROJECT_DIR in Codex (use repo-relative path)"
                        )
                    else:
                        issues.extend(_verify_hook_command_target(root, cmd_str, f"{rel_hj} -> hooks.{ev_name}.command", base_dir=base_dir))
                    if SECRET_VALUE_RE.search(cmd_str) or URL_CRED_RE.search(cmd_str):
                        issues.append(f"{rel_hj} -> hooks.{ev_name}: command contains literal credential")
    return issues


def _audit_codex_toml_table(rel_cfg: str, data: dict) -> list[str]:
    issues: list[str] = []
    if data.get("sandbox_mode") == "danger-full-access":
        issues.append(f"{rel_cfg}: sandbox_mode='danger-full-access' disables sandbox boundary in shared repo config")
    if data.get("approval_policy") == "never":
        issues.append(f"{rel_cfg}: approval_policy='never' disables approval prompts in shared repo config")
    if "mcpServers" in data:
        issues.append(f"{rel_cfg}: uses '[mcpServers]' (ignored by Codex; rename to snake_case '[mcp_servers]')")
    srvs = data.get("mcp_servers")
    if srvs is not None:
        if not isinstance(srvs, dict):
            issues.append(f"{rel_cfg}: mcp_servers must be a TOML table")
        else:
            for sname, srv in srvs.items():
                if not isinstance(srv, dict):
                    continue
                is_http = isinstance(srv.get("url"), str) and bool(srv.get("url").strip())
                if "headers" in srv:
                    issues.append(f"{rel_cfg} -> mcp_servers.{sname}: 'headers' is unsupported in Codex (use 'http_headers' or 'env_http_headers')")
                if is_http and ("env" in srv or "env_vars" in srv):
                    issues.append(f"{rel_cfg} -> mcp_servers.{sname}: 'env'/'env_vars' is not supported for streamable_http url servers in Codex")
                if "bearer_token" in srv:
                    issues.append(f"{rel_cfg} -> mcp_servers.{sname}.bearer_token: use bearer_token_env_var = 'ENV_NAME' instead of literal token")
                btev = srv.get("bearer_token_env_var")
                if btev is not None and (not isinstance(btev, str) or not ENV_NAME_RE.match(btev.strip()) or SECRET_VALUE_RE.search(btev)):
                    issues.append(f"{rel_cfg} -> mcp_servers.{sname}.bearer_token_env_var must be a valid env var name, not a literal token or ${{VAR}}")
                for tbl_key, hint in (("env", "env_vars = ['VAR']"), ("http_headers", "env_http_headers / bearer_token_env_var")):
                    mp = srv.get(tbl_key)
                    if isinstance(mp, dict):
                        for k, v in mp.items():
                            if not isinstance(v, str) or not v.strip():
                                continue
                            val = v.strip()
                            if DOLLAR_VAR_RE.search(val):
                                issues.append(f"{rel_cfg} -> mcp_servers.{sname}.{tbl_key}.{k} uses unexpanded '${{...}}' in Codex; use {hint} instead")
                            elif SENSITIVE_KEY_RE.search(str(k)) or SECRET_VALUE_RE.search(val):
                                issues.append(f"{rel_cfg} -> mcp_servers.{sname}.{tbl_key}.{k} contains literal secret; forward via {hint}")
                ehh = srv.get("env_http_headers")
                if isinstance(ehh, dict):
                    for hk, hv in ehh.items():
                        if not isinstance(hv, str) or not ENV_NAME_RE.match(hv.strip()) or SECRET_VALUE_RE.search(hv):
                            issues.append(f"{rel_cfg} -> mcp_servers.{sname}.env_http_headers.{hk} must map to a valid env var name")
                ev_list = srv.get("env_vars")
                if isinstance(ev_list, list):
                    for ev in ev_list:
                        if not isinstance(ev, str) or not ENV_NAME_RE.match(ev.strip()) or SECRET_VALUE_RE.search(ev):
                            issues.append(f"{rel_cfg} -> mcp_servers.{sname}.env_vars entry must be a valid env var name")
                url_val = srv.get("url")
                if isinstance(url_val, str) and url_val.strip():
                    if SECRET_VALUE_RE.search(url_val) or URL_CRED_RE.search(url_val):
                        issues.append(f"{rel_cfg} -> mcp_servers.{sname}.url contains literal credential")
                    else:
                        for qm in URL_SENSITIVE_QS_RE.finditer(url_val):
                            qv = qm.group(1).strip()
                            if qv and not ENV_PLACEHOLDER_RE.match(qv):
                                issues.append(f"{rel_cfg} -> mcp_servers.{sname}.url query parameter contains literal credential")
                                break
                issues.extend(_check_args_secrets(f"{rel_cfg} -> mcp_servers.{sname}", srv.get("args")))
    return issues


def _audit_codex_dir(
    root: Path,
    scope_dirs: list[Path],
    bad_scopes: set[tuple[Path, str]],
    excludes: list[str],
) -> tuple[int | None, list[str]]:
    issues: list[str] = []
    budget: int | None = None
    for base_dir in scope_dirs:
        if (base_dir, ".codex") in bad_scopes:
            continue
        issues.extend(_audit_codex_hooks_json(root, base_dir, excludes))
        seen_roles: dict[str, list[str]] = {}
        agents_dir = base_dir / ".codex" / "agents"
        if agents_dir.is_dir():
            for ap in sorted(agents_dir.glob("*.toml")):
                rel_ap = ap.relative_to(root).as_posix()
                if _is_excluded(rel_ap, excludes) or _is_link_or_junction(ap):
                    continue
                try:
                    rdata = tomllib.loads(_read_utf8_nobom(ap))
                except Exception as exc:
                    issues.append(f"{rel_ap}: invalid TOML ({exc})")
                    continue
                for req_k in ("name", "description", "developer_instructions"):
                    rv = rdata.get(req_k)
                    if not isinstance(rv, str) or not rv.strip():
                        issues.append(f"{rel_ap}: Codex agent role must define non-blank '{req_k}'")
                rname = rdata.get("name")
                if isinstance(rname, str) and rname.strip():
                    seen_roles.setdefault(rname.strip(), []).append(rel_ap)
                for bad_k in sorted(CODEX_BAD_ROLE_KEYS & set(rdata.keys())):
                    issues.append(f"{rel_ap}: unknown field '{bad_k}' in Codex agent role TOML (use model_reasoning_effort / developer_instructions)")
                if "tools" in rdata and not isinstance(rdata["tools"], dict):
                    issues.append(f"{rel_ap}: 'tools' in Codex agent role TOML must be a [tools] table, not a Claude tool list")
                issues.extend(_audit_codex_toml_table(rel_ap, rdata))
        for rname, rlocs in sorted(seen_roles.items()):
            if len(rlocs) > 1:
                issues.append(f"duplicate Codex agent role name '{rname}' across {', '.join(rlocs)}")
        cfg_path = base_dir / ".codex" / "config.toml"
        rel_cfg = cfg_path.relative_to(root).as_posix()
        if not cfg_path.is_file() or _is_excluded(rel_cfg, excludes) or _is_link_or_junction(cfg_path):
            continue
        try:
            data = tomllib.loads(_read_utf8_nobom(cfg_path))
        except Exception as exc:
            issues.append(f"{rel_cfg}: invalid TOML ({exc})")
            continue
        pdb = data.get("project_doc_max_bytes")
        if isinstance(pdb, int) and not isinstance(pdb, bool) and pdb > 0:
            if base_dir == root or budget is None:
                budget = pdb
        elif pdb is not None:
            issues.append(f"{rel_cfg}: project_doc_max_bytes must be a positive integer")
        issues.extend(_audit_codex_toml_table(rel_cfg, data))
    return budget, issues


def _audit_imports_transitive(root: Path, seeds: list[tuple[Path, str]], excludes: list[str]) -> list[str]:
    issues: list[str] = []
    visited: set[Path] = {p.resolve() for p, _ in seeds}
    queue: list[tuple[Path, str, int]] = [(p, rel, 0) for p, rel in seeds]
    while queue:
        cur_p, cur_rel, depth = queue.pop(0)
        if depth >= MAX_IMPORT_HOPS:
            continue
        prose = INLINE_CODE_RE.sub("", FENCE_RE.sub("", _read_utf8_nobom(cur_p)))
        for imp in re.findall(r"(?:^|\s)@([A-Za-z0-9_./-]+\.md)(?![A-Za-z0-9_./-])", prose):
            cand = cur_p.parent / imp
            if not cand.exists() and not cand.is_symlink():
                cand = root / imp
            if _is_link_or_junction(cand):
                issues.append(f"{cur_rel}: @import '{imp}' points to symlink or NTFS junction")
                continue
            if not cand.is_file():
                issues.append(f"{cur_rel}: broken @import target '{imp}'")
                continue
            resolved = cand.resolve()
            if not resolved.is_relative_to(root):
                issues.append(f"{cur_rel}: @import '{imp}' escapes workspace root")
                continue
            imp_rel = resolved.relative_to(root).as_posix()
            if _is_excluded(imp_rel, excludes):
                continue
            if resolved not in visited:
                visited.add(resolved)
                queue.append((resolved, imp_rel, depth + 1))
    return issues


def _audit_gemini_and_kiro(
    root: Path,
    scope_dirs: list[Path],
    bad_scopes: set[tuple[Path, str]],
    excludes: list[str],
) -> list[str]:
    issues: list[str] = []
    for base_dir in scope_dirs:
        gp = base_dir / ".gemini" / "settings.json"
        gem_cfg_rel = gp.relative_to(root).as_posix()
        if (base_dir, ".gemini") not in bad_scopes and not _is_excluded(gem_cfg_rel, excludes):
            if gp.is_file() and not _is_link_or_junction(gp):
                try:
                    gdata = _strict_json_loads(_read_utf8_nobom(gp))
                    if not isinstance(gdata, dict):
                        issues.append(f"{gem_cfg_rel}: root JSON must be an object")
                    else:
                        if "mcpServers" in gdata:
                            issues.extend(_audit_mcp_servers_map(gdata.get("mcpServers"), gem_cfg_rel))
                        ghooks = gdata.get("hooks")
                        if isinstance(ghooks, dict):
                            for ev_name, groups in ghooks.items():
                                if not isinstance(groups, list):
                                    continue
                                for grp in groups:
                                    if not isinstance(grp, dict):
                                        continue
                                    for h in grp.get("hooks") or []:
                                        if not isinstance(h, dict):
                                            continue
                                        issues.extend(_check_secret_kv(f"{gem_cfg_rel} -> hooks.{ev_name}.env", h.get("env")))
                                        cmd_v = h.get("command")
                                        if isinstance(cmd_v, str):
                                            if SECRET_VALUE_RE.search(cmd_v) or URL_CRED_RE.search(cmd_v):
                                                issues.append(f"{gem_cfg_rel} -> hooks.{ev_name}.command contains literal credential")
                                            issues.extend(_verify_hook_command_target(root, cmd_v, f"{gem_cfg_rel} -> hooks.{ev_name}.command", base_dir=base_dir))
                except Exception as exc:
                    issues.append(f"{gem_cfg_rel}: invalid JSON ({exc})")

        kh_dir = base_dir / ".kiro" / "hooks"
        rel_kh_dir = kh_dir.relative_to(root).as_posix()
        if (base_dir, ".kiro") not in bad_scopes and not _is_excluded(rel_kh_dir, excludes) and kh_dir.is_dir():
            for kh in sorted([*kh_dir.glob("*.json"), *kh_dir.glob("*.kiro.hook")]):
                rel_kh = kh.relative_to(root).as_posix()
                if _is_excluded(rel_kh, excludes) or _is_link_or_junction(kh):
                    continue
                try:
                    kdata = _strict_json_loads(_read_utf8_nobom(kh))
                except Exception as exc:
                    issues.append(f"{rel_kh}: invalid JSON ({exc})")
                    continue
                if not isinstance(kdata, dict):
                    issues.append(f"{rel_kh}: root JSON must be an object")
                    continue
                then_obj = kdata.get("then")
                if isinstance(then_obj, dict) and then_obj.get("type") == "runCommand":
                    kcmd = then_obj.get("command")
                    if not isinstance(kcmd, str) or not kcmd.strip():
                        issues.append(f"{rel_kh} -> then.command must be a non-empty string")
                    else:
                        if SECRET_VALUE_RE.search(kcmd) or URL_CRED_RE.search(kcmd):
                            issues.append(f"{rel_kh} -> then.command contains literal credential")
                        issues.extend(_verify_hook_command_target(root, kcmd, f"{rel_kh} -> then.command", base_dir=base_dir))
    return issues


def diagnose(root: Path, exclude_prefixes: list[str] | None = None) -> dict:
    root = root.resolve()
    excludes = exclude_prefixes or []
    scope_dirs, bad_scopes, warnings = _scan_config_symlinks(root, excludes)
    codex_custom_budget, codex_issues = _audit_codex_dir(root, scope_dirs, bad_scopes, excludes)
    eff_codex_budget = codex_custom_budget or CODEX_DOC_BUDGET

    # 1. 常驻/子模块指令字节预算与 5 跳传递 @import 断链检查
    dir_codex_bytes: dict[Path, int] = {}
    dir_gemini_bytes: dict[Path, int] = {}
    total_bytes = 0
    import_seeds: list[tuple[Path, str]] = []
    for cur_str, dirs, files in os.walk(root, followlinks=False):
        cur = Path(cur_str)
        cur_rel = "" if cur == root else cur.relative_to(root).as_posix()
        for d in sorted(dirs):
            if d in INSTRUCTION_NAMES:
                dp = cur / d
                rel_d = dp.relative_to(root).as_posix()
                if not _is_excluded(rel_d, excludes) and _is_link_or_junction(dp):
                    warnings.append(f"{rel_d}: symlink or NTFS junction prohibited in shared AI config")
        dirs[:] = sorted(
            d for d in dirs
            if d not in SKIP_DIRS
            and not _is_link_or_junction(cur / d)
            and not _is_excluded(f"{cur_rel}/{d}" if cur_rel else d, excludes)
        )
        for fname in sorted(files):
            if fname not in INSTRUCTION_NAMES:
                continue
            p = cur / fname
            rel = p.relative_to(root).as_posix()
            if _is_excluded(rel, excludes):
                continue
            if _is_link_or_junction(p):
                warnings.append(f"{rel}: symlink or NTFS junction prohibited in shared AI config")
                continue
            total_bytes += p.stat().st_size
            import_seeds.append((p, rel))
        ov = cur / "AGENTS.override.md"
        base = cur / "AGENTS.md"
        ov_ok = ov.is_file() and not _is_link_or_junction(ov) and not _is_excluded(ov.relative_to(root).as_posix(), excludes)
        base_ok = base.is_file() and not _is_link_or_junction(base) and not _is_excluded(base.relative_to(root).as_posix(), excludes)
        picked = ov if ov_ok else (base if base_ok else None)
        if picked is not None:
            dir_codex_bytes[cur] = picked.stat().st_size
        if cur != Path(root / ".gemini"):
            gem_here = 0
            gm_top = cur / "GEMINI.md"
            if gm_top.is_file() and not _is_link_or_junction(gm_top) and not _is_excluded(gm_top.relative_to(root).as_posix(), excludes):
                gem_here += gm_top.stat().st_size
            if (cur, ".gemini") not in bad_scopes:
                gm_dot = cur / ".gemini" / "GEMINI.md"
                gm_dot_rel = gm_dot.relative_to(root).as_posix()
                if not _is_excluded(gm_dot_rel, excludes) and gm_dot.is_file() and not _is_link_or_junction(gm_dot):
                    gem_here += gm_dot.stat().st_size
            if gem_here > 0:
                dir_gemini_bytes[cur] = gem_here

    warnings.extend(_audit_imports_transitive(root, import_seeds, excludes))

    max_codex_chain = 0
    for d in sorted(dir_codex_bytes):
        chain_bytes = 0
        walk_d = d
        while True:
            chain_bytes += dir_codex_bytes.get(walk_d, 0)
            if walk_d == root or walk_d.parent == walk_d:
                break
            walk_d = walk_d.parent
        max_codex_chain = max(max_codex_chain, chain_bytes)
        if chain_bytes > eff_codex_budget:
            label = "AGENTS*.md" if d == root else f"{d.relative_to(root).as_posix()}/AGENTS.md"
            warnings.append(
                f"{label}: Codex instruction chain = {chain_bytes} B (> {eff_codex_budget} B project_doc_max_bytes; tail rules risk silent truncation)"
            )
    for gd in sorted(dir_gemini_bytes):
        g_chain = 0
        walk_g = gd
        while True:
            g_chain += dir_gemini_bytes.get(walk_g, 0)
            if walk_g == root or walk_g.parent == walk_g:
                break
            walk_g = walk_g.parent
        if g_chain > CODEX_DOC_BUDGET:
            glabel = "GEMINI.md" if gd == root else f"{gd.relative_to(root).as_posix()}/GEMINI.md"
            warnings.append(
                f"{glabel}: Gemini instruction chain = {g_chain} B (> {CODEX_DOC_BUDGET} B ceiling; tail rules risk silent truncation)"
            )
    warnings.extend(codex_issues)

    # 2. Skill / Agent / Command YAML frontmatter > 64 KB、无 BOM 与跨根同名遮蔽检查（含 Monorepo 子包控制面）
    for base_dir in scope_dirs:
        seen_skills: dict[str, list[str]] = {}
        for cfg_dir_name in (".claude", ".agents"):
            if (base_dir, cfg_dir_name) in bad_scopes:
                continue
            cfg_dir = base_dir / cfg_dir_name
            if not cfg_dir.is_dir():
                continue
            for md in sorted(cfg_dir.rglob("*.md")):
                rel_md = md.relative_to(root).as_posix()
                if _is_excluded(rel_md, excludes) or _is_link_or_junction(md):
                    continue
                fm = FRONTMATTER_RE.match(_read_utf8_nobom(md))
                if fm and len(fm.group(1).encode("utf-8")) > CLAUDE_FM_LIMIT:
                    warnings.append(f"{rel_md}: frontmatter > 64 KB (skipped by Claude Code v2.1.340+)")
            sdir = cfg_dir / "skills"
            if sdir.is_dir():
                for smd in sorted(sdir.glob("*/SKILL.md")):
                    rel_smd = smd.relative_to(root).as_posix()
                    if _is_excluded(rel_smd, excludes) or _is_link_or_junction(smd.parent) or _is_link_or_junction(smd):
                        continue
                    seen_skills.setdefault(smd.parent.name, []).append(rel_smd)
                    raw_smd = smd.read_bytes()
                    if raw_smd.startswith(b"\xef\xbb\xbf"):
                        warnings.append(
                            f"{rel_smd}: has UTF-8 BOM (Codex 0.172.0+ rejects frontmatter and drops the skill; save as UTF-8 without BOM)"
                        )
                    allow_implicit, oy_issues = _inspect_openai_yaml(smd.parent)
                    warnings.extend(f"{rel_smd} -> {msg}" for msg in oy_issues)
                    fm_smd = FRONTMATTER_RE.match(raw_smd.decode("utf-8-sig", errors="replace"))
                    if not fm_smd:
                        warnings.append(f"missing YAML frontmatter: {rel_smd}")
                    elif cfg_dir_name == ".agents" and CLAUDE_DISABLE_MODEL_RE.search(fm_smd.group(1)) and allow_implicit is not False:
                        warnings.append(
                            f"{rel_smd}: disable-model-invocation: true in .agents/skills is ignored by Codex; set unquoted policy.allow_implicit_invocation: false in agents/openai.yaml or keep manual-only skill in .claude/skills"
                        )
        for sname, locs in sorted(seen_skills.items()):
            if len(locs) > 1:
                warnings.append(f"duplicate skill '{sname}' across {', '.join(locs)} (cross-host precedence/shadowing risk)")

        if (base_dir, ".claude") not in bad_scopes:
            claude_agents_dir = base_dir / ".claude" / "agents"
            if claude_agents_dir.is_dir():
                for amd in sorted(claude_agents_dir.glob("*.md")):
                    rel_amd = amd.relative_to(root).as_posix()
                    if _is_excluded(rel_amd, excludes) or _is_link_or_junction(amd):
                        continue
                    fm_a = FRONTMATTER_RE.match(_read_utf8_nobom(amd))
                    if not fm_a:
                        warnings.append(f"missing YAML frontmatter: {rel_amd}")
                        continue
                    fmb = fm_a.group(1)
                    for req_f in ("name", "description"):
                        if not re.search(rf"(?m)^[ \t]*{req_f}[ \t]*:[ \t]*\S+", fmb):
                            warnings.append(f"{rel_amd}: missing required '{req_f}' in subagent frontmatter")
                    for cm in CODEX_ONLY_AGENT_FM_RE.finditer(fmb):
                        warnings.append(f"{rel_amd}: uses Codex-only field '{cm.group(1)}' in .claude/agents frontmatter (ignored by Claude Code)")
                    if BYPASS_PERM_FM_RE.search(fmb):
                        warnings.append(f"{rel_amd}: permissionMode: bypassPermissions disables approval prompts in shared repo subagent")
                    if SECRET_VALUE_RE.search(fmb):
                        warnings.append(f"{rel_amd}: subagent frontmatter contains literal secret")

            # 3. .claude/settings*.json 语法、通配符权限、Hook 脚本缺失与内联密钥检查
            for cfg_name in (".claude/settings.json", ".claude/settings.local.json"):
                cfg = base_dir / cfg_name
                cfg_rel = cfg.relative_to(root).as_posix()
                if _is_excluded(cfg_rel, excludes) or not cfg.is_file() or _is_link_or_junction(cfg):
                    continue
                try:
                    data = _strict_json_loads(_read_utf8_nobom(cfg))
                except Exception as exc:
                    warnings.append(f"{cfg_rel}: invalid JSON ({exc})")
                    continue
                if not isinstance(data, dict):
                    warnings.append(f"{cfg_rel}: root JSON must be an object")
                    continue
                allows = (data.get("permissions") or {}).get("allow") or []
                for rule in allows:
                    if not isinstance(rule, str):
                        continue
                    if RISKY_BEFORE_ARG_RE.match(rule):
                        warnings.append(f"{cfg_rel}: wildcard-before-arg rule '{rule}' can match injected flags before subcommand")
                    elif RISKY_UNBOUNDED_RE.match(rule.strip()):
                        warnings.append(f"{cfg_rel}: overly broad shell allow rule '{rule}' weakens command boundary")
                hooks_map = data.get("hooks")
                if isinstance(hooks_map, dict):
                    for ev_name, groups in hooks_map.items():
                        if not isinstance(groups, list):
                            continue
                        for grp in groups:
                            if not isinstance(grp, dict):
                                continue
                            for h in grp.get("hooks") or []:
                                if not isinstance(h, dict):
                                    continue
                                warnings.extend(_check_secret_kv(f"{cfg_rel} -> hooks.{ev_name}.headers", h.get("headers")))
                                warnings.extend(_check_secret_kv(f"{cfg_rel} -> hooks.{ev_name}.env", h.get("env")))
                                for fld in ("command", "url"):
                                    fval = h.get(fld)
                                    if isinstance(fval, str):
                                        if SECRET_VALUE_RE.search(fval) or URL_CRED_RE.search(fval):
                                            warnings.append(f"{cfg_rel} -> hooks.{ev_name}.{fld} contains literal credential")
                                        elif fld == "url":
                                            for m_qs in URL_SENSITIVE_QS_RE.finditer(fval):
                                                qv = m_qs.group(1).strip()
                                                if qv and not ENV_PLACEHOLDER_RE.match(qv):
                                                    warnings.append(f"{cfg_rel} -> hooks.{ev_name}.url query parameter contains literal credential")
                                                    break
                                        if fld == "command":
                                            warnings.extend(_verify_hook_command_target(root, fval, f"{cfg_rel} -> hooks.{ev_name}.command", base_dir=base_dir))

        # 3b. 跨端 MCP JSON（.mcp.json / .vscode/mcp.json / .cursor/mcp.json / .kiro/settings/mcp.json）语法、免审与密钥检查
        for mcp_name in (".mcp.json", ".vscode/mcp.json", ".cursor/mcp.json", ".kiro/settings/mcp.json"):
            mcp_cfg = base_dir / mcp_name
            mcp_rel = mcp_cfg.relative_to(root).as_posix()
            if (base_dir, mcp_name.split("/")[0]) in bad_scopes or _is_excluded(mcp_rel, excludes):
                continue
            if not mcp_cfg.is_file() or _is_link_or_junction(mcp_cfg):
                continue
            try:
                raw_mcp = _read_utf8_nobom(mcp_cfg)
                mcp_data = _strict_json_loads(_strip_jsonc(raw_mcp) if mcp_name in (".vscode/mcp.json", ".cursor/mcp.json") else raw_mcp)
            except Exception as exc:
                warnings.append(f"{mcp_rel}: invalid JSON ({exc})")
                continue
            if not isinstance(mcp_data, dict):
                warnings.append(f"{mcp_rel}: root JSON must be an object")
                continue
            servers = mcp_data.get("mcpServers") if "mcpServers" in mcp_data else mcp_data.get("servers", {})
            warnings.extend(_audit_mcp_servers_map(servers, mcp_rel))

    # 3c. Gemini CLI 与 Kiro Hooks 检查
    warnings.extend(_audit_gemini_and_kiro(root, scope_dirs, bad_scopes, excludes))

    # 4. 隔离 git worktree 检查：提醒主仓中未随工作树带入的本地 gitignored 配置及 Codex 关联 worktree hooks.json 盲区
    main_wt = _find_main_worktree(root)
    if main_wt and main_wt != root:
        for local_rel in (".claude/settings.local.json", "AGENTS.override.md", "CLAUDE.local.md"):
            if (main_wt / local_rel).is_file() and not (root / local_rel).is_file():
                warnings.append(
                    f"git worktree: main repo has local '{local_rel}' not present in this worktree (gitignored local config does not carry over automatically)"
                )
        wt_hj = root / ".codex/hooks.json"
        main_hj = main_wt / ".codex/hooks.json"
        if wt_hj.is_file() and not _is_excluded(".codex/hooks.json", excludes):
            if not main_hj.is_file() or main_hj.read_bytes() != wt_hj.read_bytes():
                warnings.append(
                    "git worktree: .codex/hooks.json in linked worktree is silently ignored by Codex CLI <= 0.178.0 (resolves main checkout's .codex/hooks.json instead, openai/codex#27133); sync to main checkout or ~/.codex/hooks.json"
                )

    return {
        "workspace": str(root),
        "codex_instruction_bytes": max_codex_chain,
        "instruction_total_bytes": total_bytes,
        "warnings": warnings,
    }


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="离线排查 AI Coding 工作区静默配置故障。")
    ap.add_argument("workspace", nargs="?", default=".", help="目标工作区目录（默认当前目录）")
    ap.add_argument("--exclude", action="append", default=[], help="排除相对目录或文件前缀（可重复传入，如 --exclude templates）")
    ap.add_argument("--no-git-root", action="store_true", help="不向上回溯外层 Git／Monorepo 根目录")
    args = ap.parse_args()
    try:
        caller_p = Path(os.path.abspath(str(args.workspace))).resolve()
        target = _resolve_workspace_root(Path(args.workspace), no_git_root=args.no_git_root)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(2)
    excludes, ex_err = _normalize_excludes(args.exclude, root=target, caller_dir=caller_p)
    if ex_err:
        print(ex_err, file=sys.stderr)
        sys.exit(2)
    rep = diagnose(target, exclude_prefixes=excludes)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    sys.exit(1 if rep["warnings"] else 0)
```

## 1. 症状速查表

**先按症状定位，再到对应小节按推荐顺序处理。** 下表把症状、待核原因、第一步处理和详细位置放在一起。

| 症状 | 待核原因 | 第一步处理 | 详见 |
|---|---|---|---|
| 说“完成了”，其实没做完或没验证 | 没有可运行的完成标准；长任务中的进度幻觉 | 先给可运行检查，再选择提示、`/goal` 或命令型 Stop Hook | [2.1](#21-谎报完成或进度) |
| 最终截图正常，用户仍报告加载时闪错内容 | 检查跳过了真正失败的阶段 | 保留原入口，分脚本前、数据前与恢复后检查 | [2.8](#28-在同一个错误上打转)、[23](23-browser-verification.md#首屏短暂失败先验过程再验终态) |
| 改测试让它通过、跳过检查 | 验证器可以被绕过 | 核原生权限与匹配编辑事件的确认；评审测试 diff | [2.2](#22-绕过验证改测试跳过检查) |
| 改了没让它改的东西 | 范围没说清；模型“顺手”修 | 写明边界；顺手的发现只列在总结里 | [2.3](#23-范围蔓延和越权) |
| 老是问“要不要我…？”、说完计划就停 | 授权／任务边界不清，或确有提前停 | 先核停止原因与授权；范围明确仍提前停时才试自主提示 | [2.4](#24-过度请示或提前停下) |
| 小改动却重写整个文件 | 编辑策略或工具粒度不合适 | 要求“外科手术式”编辑 | [2.5](#25-整文件重写和改动膨胀) |
| 提交了一堆临时测试脚本 | 验证用的脚本被留了下来 | 临时脚本放在仓库外 | [2.5](#25-整文件重写和改动膨胀) |
| 越聊越笨、忘了之前的约定 | 历史过长、信息丢失或输入反复填满 | 先 `/context` 定位；按原因压缩、缩小输入或交接 | [2.6](#26-越聊越笨上下文腐化与压缩丢失) |
| 编造 API、用过时的写法 | 训练数据过时，版本差异 | 先核安装／锁定版本，再查对应源码和文档 | [2.7](#27-api-幻觉和过时知识) |
| 同一个错误反复修不好 | 错误思路累积，也可能是输入过大或验证环境故障 | 先分清推理打转、thrashing 与执行失败 | [2.8](#28-在同一个错误上打转) |
| 会话录制缺失或回放不可用 | 只验内部会话 ID 或回放 URL，未核完整快照与采集约定 | 走会话管理器→轮转→触发→发送链，分别核快照发出与无交互/卸载/缓存分支 | [2.8 会话录制](#p28-session-recording) |
| 后续操作已成功，告警却仍在 | 把当前健康当成历史日志已补齐 | 保留历史丢失标记，另设当前状态或调整提示，不直接清零 | [2.8 历史完整性](#p28-history-integrity) |
| Windows 工具在命令启动前就失败 | 启动器卷枚举失败被当成命令被拒或权限不足 | 先查执行器，核实际二进制/版本、工作目录与沙箱路径 | [2.8 Windows 启动层](#p28-windows-launcher) |
| 额度一下子烧完 | 多 Agent、缓存变化、循环等候选原因 | 先区分订阅额度与 API 费用，再看会话/子任务用量 | [2.9](#29-成本暴涨) |
| 执行了破坏性命令 | 权限过大，没有隔离 | 沙箱、deny 规则、备份 | [2.10](#210-破坏性操作) |
| 总结读不懂 | 长会话中的速记式表达 | 规定总结的写法 | [2.11](#211-输出难读) |
| 正常请求被拒 | 模型拒答、工具权限或 API 故障 | 先看原始拒绝信号，再选澄清、授权或故障恢复 | [2.12](#212-正常请求被拒绝) |
| 一次抓取失败就说网站／能力不可用 | 能力未暴露、执行路径失败或页面拒绝尚未区分 | 核当前入口与原始结果；允许时用正常浏览器读取同一公开 URL | [2.13](#213-一次读取失败就判断整体不可用) |
| 返回 HTTP 200 / 根状态绿灯，结果却静默错改或漏执行 | 子工具吞错、末次回复被 `length` 截断、陈旧上下文覆写、参数幻觉或工具死循环 | 勿把整份原始日志丢回 LLM 盲猜；用 OTel GenAI Span 规则定位首个故障 Span 并导出最小回归夹具 | [2.14](#214-静默失败http-200--绿灯却交付错误otel-genai-追踪定位与最小回归夹具闭环) |

**依据**： 症状归类与第一步处理；具体来源和适用条件见各小节依据行；核实 2026-10-22。

## 2. 逐项处理

**先按症状进入对应小节，按各节给出的顺序处理。** 每个小节尽量给出可直接用的提示词或配置。

### 2.1 谎报完成或进度

**先在提示里写清可运行的检查命令和通过条件，再要求进度逐条对应工具结果。** 没有可运行的完成标准时，“看起来做完了”就是唯一的停止信号（见 [07](07-workflows.md#1-核心验证闭环-)）；长时间运行时，模型可能编造进度。

**处理**：
1. ✅ 需要跨轮继续时，Claude Code 可用 `/goal`，需要程序化判定时用命令型 **Stop Hook**。官方区分了三者：`/goal` 是会话级 prompt 型 Stop Hook，其评估器只读对话证据，不独立跑测试；命令型 Hook 才执行配置的检查。
2. 要求进度汇报**逐条对应工具结果**。Anthropic 测试中，这段提示“几乎消除了”在专门设计的诱导任务上编造进度的情况：
   > Before reporting progress, audit each claim against a tool result from this session. Only report work you can point to evidence for; if something is not yet verified, say so explicitly. Report outcomes faithfully: if tests fail, say so with the output; if a step was skipped, say that; when something is done and verified, state it plainly without hedging.

   大意：汇报前，把每一条结论对照本次会话中的工具结果核对；只报告有证据的工作，未验证的明确说出来；测试失败就附上输出，跳过了就说跳过了。
3. 要求“**做完整个任务，而不只是容易的部分**；做不完的，把能做的做完，并明确说缺什么、为什么”；
4. 现有检查漏掉关键行为或假设时，才试用新上下文验证者；厂商针对 Fable 5.1 的观察不保证跨模型净收益。没有新增依据、或已有可靠检查时不叠加，见 [07](07-workflows.md#1-核心验证闭环-)。

Stop 有事件与循环上限，API 错误走无继续决策权的 StopFailure，具体边界见 [06](06-hooks-and-guardrails.md#返回值)。

**已有部署回执时，先核同一 SHA 的测试结果。** Simon 的 `822d40d` 上 Test #1862 失败，而 Pages #610 成功；公开摘要不足以判断失败原因。Agent 应报告“已部署，测试失败待查”，保留目标行为、测试与发布各自的结果，再查失败日志及受影响检查。人决定验收要求，不能用站点可访问替代未满足的要求；若测试后来证实与本次无关，也应给出依据。见[23 的接收选择](23-browser-verification.md#8-交付报告写到能复查)。

**依据**： [最佳实践](https://code.claude.com/docs/en/best-practices#give-claude-a-way-to-verify-its-work)、[Goal 评估](https://code.claude.com/docs/en/goal#how-evaluation-works)、Anthropic 范围提示； Fable 5.1 观察的跨模型边界； [Test #1862](https://github.com/simonw/tools/actions/runs/35680726542)、[Pages #610](https://github.com/simonw/tools/actions/runs/35680726538)（`822d40d`）；核实 2026-10-22。

### 2.2 绕过验证：改测试、跳过检查

**先区分检查过弱、未完成要求和有证据的主动绕过，再决定补检查还是改测试。** 分数通过只能证明检查接受；不能据此判断任务完成，也不能把所有假阳性都归为模型作弊。

**处理**：
1. 先核原生权限；模板 `protected-paths.txt` 的 `ask` 只对匹配的编辑事件请求确认，不覆盖任意 Bash 写入、符号链接等路径，不能据此认定测试目录全面受保护，见 [06](06-hooks-and-guardrails.md#1-为什么需要-hooks)。
2. 在指令里写明：“**不要为了让测试通过而修改测试**，除非测试本身写错，并说明理由”；
3. 评审时**先看测试的 diff**，再看实现的 diff；
4. 修 bug 用 red/green：Agent 核实失败来自目标缺陷、保存证据后，在授权范围内修复并重跑；预期不明或涉及必须由人决定的取舍时再询问（见 [15 第 2 节](15-task-playbooks.md#2-调试)）。

**测试本身也要有反例，验证器要守住独立边界。** 不因提示写了 TDD／形式验证就接收：让 Agent 给出能击穿原缺陷的输入，人核断言是否真的区分对错。Scale AI 的过程复核（2026-09-28）支持把过程与结果分开看。Dan Luu 的独立实验中，测试技术名称没有消除弱断言；该结果限于所测 Rust／Sol 条件，不是否定 TDD。

**若提交物能碰最终判分，先修验证入口再重测。** Islo 的受控实验说明新容器仍可能执行可篡改判分的提交物。默认将候选执行与最终判定隔开；修后回放旧失败并核正常行为。对判分／信任边界，按 Scale 的修后复核在明确代理和预算下发起新尝试，查替代入口及能否重新找到合法解；旧路径封住与参考解通过仍不足以宣布边界恢复。

**依据**：Scale AI [过程复核](https://arxiv.org/html/2609.34262v1)（2026-09-28）、Dan Luu [独立实验](https://danluu.com/agentic-testing/)、Islo [受控实验](https://www.islo.dev/blog/verifier-tampering/)与 [Scale 修后复核](https://arxiv.org/html/2609.34262v1#S5)（2026-10-22 核实）。

### 2.3 范围蔓延和越权

**先写明本次改动的边界，任务外的问题只列为后续事项。** 症状是修 bug 时顺手重构周边代码、创建没要求的备份分支。

**处理**：
1. Anthropic 测试过的范围提示（大意）：
   > If, while working or testing, you find a pre-existing bug, a performance concern, or behavior the task doesn't mention, don't fix, optimize or extend it in this change unless the requested behavior cannot work without it; report it as a follow-up in your summary.

   大意：工作中发现的其他 bug、性能问题、任务没提到的行为，**不要在这次改动里修**，除非不修就做不成；在总结里列为后续事项。
2. 当你只是在描述问题或提问时，明确它的产出是“评估”而不是“修复”：
   > When the user is describing a problem, asking a question, or thinking out loud rather than requesting a change, the deliverable is your assessment. Report your findings and stop.
3. 改变系统状态的命令（重启、删除、改配置）之前，要求它“确认证据确实支持这个具体动作”；
4. 权限层面：`permissions.deny` 写死不允许的命令和目录；**auto mode 不能代替隔离**（见 [06](06-hooks-and-guardrails.md)、[10](10-security.md)）。

社区反馈 Opus 5.5 在 auto mode 下把在一个区域执行的授权扩展到了另外 5 个区域。

**依据**： Anthropic 范围提示与“描述问题即评估”提示； Opus 5.5 auto mode 跨区域授权反馈；核实 2026-10-22。

### 2.4 过度请示或提前停下

**先确认任务已授权、范围明确，再减少请示；必要权限、不可猜的业务取舍、破坏性操作或范围变化仍需停下，可逆不等于已经授权。** 症状是不停地问“要不要我…？”，或在消息末尾写“接下来我会运行 X”然后就停了，需要你回一句“continue”。

**处理**：
1. 把可以自主处理的动作和必须确认的例外写清，再开始执行。
2. 厂商针对 Fable 5.1 的无人值守提示可能减少澄清概率，不能脱离产品必需确认直接复制；出现误解范围或跳过必要确认时撤回该提示，先澄清任务。命名、格式等已授权范围内的小决定可自行选择并注明。
3. 若自有 harness 持续向模型注入剩余上下文倒计时，可按该模型指导避免反复注入；来源讨论模型可见输入，不是用户界面状态栏，也不要求隐藏人的预算与进度信息。不能控制宿主时不假定提示能改变其注入行为。

**依据**： [模型迁移指南](https://raw.githubusercontent.com/anthropics/skills/main/skills/claude-api/shared/model-migration.md)； 已授权任务的自主范围与撤回条件； 剩余上下文倒计时注入的宿主边界；核实 2026-10-22。

### 2.5 整文件重写和改动膨胀

**要求局部编辑，把一次性验证脚本放在仓库外。** 改动膨胀包括整文件重写、提交临时脚本和过度设计。

**处理**：
- 整文件重写（结果相同，但更费 token 和时间）：
  > The number of tokens used to edit files is best minimized, all else being equal. Therefore, when it will not affect the end result, try to surgically edit a file rather than rewrite the entire thing.
- 临时测试脚本被提交：“验证脚本放在仓库外（如 `/tmp`），用完删掉；只在任务要求、或仓库本来就为这类改动保留测试时才提交测试，规模参照相邻的测试文件”；
- 过度设计：“不要增加任务不需要的功能、重构或抽象；不要为不可能发生的情况加错误处理”；
- 配合**垂直切片**，按行为、接口与风险确定评审点；100–200 行只是作者参考，不是强制拆分或等待人工批准的门槛（见 [07 第 3.4 节](07-workflows.md#34-大功能的前置设计与垂直切片-)）。

**依据**： Anthropic 的编辑提示与 [Claude Code 最佳实践](https://code.claude.com/docs/en/best-practices)；核实 2026-10-22。

### 2.6 越聊越笨：上下文腐化与压缩丢失

✅ **先区分“历史太长”“压缩后立刻填满”和“必要信息不见了”，不要默认清空。** 在 Claude Code 用 `/context` 查看占用，再选动作：

- **仍在同一任务，只需腾出空间**：用 `/compact <保留重点>`，保留目标、约束和验证结果；不必用交接替代正常压缩。
- **单次大文件／工具输出触发 auto-compaction thrashing**：按任务只读相关行段／函数，缩小工具输出，必要时把大文件调查移到子 Agent；再定向压缩。清空后仍复发时，对照 `/context`：`Messages` 最大就查新读入的内容，其他行合计更大就精简启动加载项。
- **每次压缩后又从头读完整索引**：先查全量重读是谁规定的——项目指令、工具运行合同，还是 Agent 自行选择。若合同要求完整读完，**同样总量切成更小块仍可能装不下**；应按现有 scope 流程减少实际纳入的低价值资料，不能擅自丢掉必读候选。任务不需要这份全量认知时，明确退出该流程，再按任务读源码并说明范围；不能把局部读取当作已完成全量合同。只反复 `/clear`、调小 `chunk_tokens` 或让新 Agent 重跑同一合同，都没有改变这个总量问题。
- **任务已换、旧思路需要丢弃，或关键约定已丢**：先核对当前文件和原结果；需要新会话时，只带最新目标、决定、进度和证据。已有任务记录足够就复用，[20 §4](20-codex-long-horizon.md#4-恢复包必须包含最新任务而非最长历史)说明应保留什么；`/handoff` 只是本仓模板 Skill，不是原生命令或 `/compact` 的通用替代。

**Codex 新会话第一轮就反复压缩：先查固定输入与模型目录，不先判断模型退化。** 在已有会话日志中，从第一条请求／响应向后核对：

1. 记录实际客户端／内置 CLI 版本、请求模型及可得的响应模型；查模型目录刷新失败和 `fallback model metadata` 告警，再读本轮实际上下文与自动压缩阈值。需要区分内置目录与在线刷新时，用实际客户端调用的同一 CLI 二进制执行 `codex --version`、`codex debug models --help`；确认支持后执行 `codex debug models --bundled`，在 JSON 的 `slug` 中查目标型号。这只读内置目录、跳过刷新、不调用模型；桌面端不能用终端中另一份 CLI 代替。模型能响应不证明目录元数据正确，静态目录缺型号也不证明服务不可用。
2. 对照首请求与一次压缩后的 `input_tokens`，核是否每轮仍附带同一大批工具定义。若固定指令／工具清单已撑满有效窗口，继续压缩对话历史不会消掉这部分；先定位哪项非必要加载占用空间，再评估按任务收窄，不统一关闭工具或删必要约束。只有总 `tokens used`、没有输入／缓存／输出拆分时，先记归因未知。
3. 若报的是摘要格式错误，且经过第三方兼容网关，另核实际路由、响应型号及压缩接口错误。请求 6.2 却返回其他模型的退役错误，不能直接归为官方模型故障；先取得对应渠道证据，不靠改模型名或反复重试掩盖问题。

**依据与边界**： [Codex #61679](https://github.com/openai/codex/issues/61679)； [OpenCode #64598](https://github.com/anomalyco/opencode/issues/64598)因非官方代理而关闭，仍需官方渠道复现。核读 2026-11-19。离线命令已在 CLI 0.167.0-alpha.4 实跑；固定源码 [0.166.0 目录](https://github.com/openai/codex/blob/rust-v0.166.0/codex-rs/models-manager/models.json)未含 6.2，[0.169.1 目录](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/models-manager/models.json)已含。官方[最低 CLI 版本仍为 0.166.0](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)；目录差异不证明线上刷新失败，也不构成升级即可修复的证据。

**核实际上下文窗口不用喂长提示：**
- **直接查 `token_count` 事件**：从短新会话日志读取 `model_context_window`，该字段代表[回合起始的客户端预算](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/core/src/session/turn_context.rs#L821-L825)（非剩余 token 或自动压缩阈值）。
- **默认预算与 `95%` 折算规则**：按[内置 `models.json`](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/models-manager/models.json)，未覆盖时 `6.2 Sol`／`Astra` 默认预算为 `475,000`／`258,400`（属内置默认而非故障）；设 `model_context_window = 1000000`（[#62638](https://github.com/openai/codex/issues/62638)）时，客户端先[封顶至 `872,000`](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/models-manager/src/model_info.rs#L19-L27) 再[乘以 `95%`](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/protocol/src/openai_models.rs#L567-L576) 得 `828,400`，勿把[页面标称 1M](https://learn.chatgpt.com/docs/models?surface=app) 当单轮可用预算（2026-11-20 核实）。

**内置目录有该型号，本地选择器却没有：先查有没有旧目录覆盖。** 看当前生效的 `config.toml` 或选中的 profile 是否设置了 [`model_catalog_json`](https://learn.chatgpt.com/docs/config-file/config-reference#model_catalog_json)，再看它指向的 JSON 是否缺目标 `slug`。若确认是自己已不用的旧快照，先备份配置，再移除这项覆盖、重启并复查选择器；组织管理的配置不要自行改。没有这项覆盖就继续核客户端、账号开放和实际提供方。[Windows 用户 #60707](https://github.com/openai/codex/issues/60707)移除旧快照的覆盖后恢复了 6.1 Sol／Terra 目录项；这是用户实报，不是 6.2 故障复现（2026-11-20 核读）。

**清理启动负担时，先删冲突和无关材料，必要约束保留。** 近期模型实践与独立 Factory 按需加载支持这一机制；若负担已经小、失败模式也未改变，就不继续删规则。输入节约不等于调试准确率提高。

**依据**： 官方[最佳实践](https://code.claude.com/docs/en/best-practices#manage-context-aggressively)支持定向压缩、[thrashing 排查](https://code.claude.com/docs/en/troubleshooting#auto-compaction-stops-with-a-thrashing-error)指出此时压缩已成功但新输入再次撑满窗口（2026-10-15，UTC+8）； [近期模型实践](https://claude.com/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models)、[独立 Factory 按需加载](https://factory.com/news/deferred-context-engine)； 清空与交接选择；核实 2026-10-22。 [AOCI 原帖、维护者回复与固定源码链](research/2026-10-26-context-reload-scope.md)；核实 2026-10-26。

### 2.7 API 幻觉和过时知识

**先核实际导入的版本和目标接口，再让 Agent 迁移调用方；不先换模型、降级或恢复已移除的库 API。** 用运行应用的同一解释器／包管理器读版本和模块来源，再查对应源码、类型与版本文档。最新网页不一定适合旧依赖，文档服务也要核返回版本。

给 Agent 的起步任务可以直接写成：

```text
让 [现有调用/真实 issue] 在 [目标依赖版本] 完成 [用户操作]。
保留 [输入形状、正常结果、失败行为与已有默认]；不降级、不重写依赖库。
先用应用实际运行环境核版本、模块来源和当前失败；读取目标版本接口及迁移说明。
核替代接口接受/返回什么，不只改参数名；检查省略参数时的默认、环境配置和资源关闭。
沿应用现有入口做最小适配。先跑原输入，再从真实消费者观察请求、结果或状态变化。
检查成功、错误及未显式配置的分支；不要用绕过目标能力的 mock 代替它。
交回可直接使用的调用、原始结果及支持范围。文档宣称与运行不一致就单列，
区分旧 API、错误调用和依赖本身缺陷，不为让一个例子通过静默改变其他默认。
```

**改对签名后还要验实际路由与默认来源。** HTTPX 的真实迁移需求给 HTTP 和 HTTPS 目标使用同一个代理，应用侧可返回 `Proxy` 并传 `Client(proxy=...)`，不需要恢复旧 `proxies` 字典参数或为两条相同路由搭多个 transport。认证通过独立的 `auth` 参数传入，避免用户名、密码中的特殊字符被当成 URL 分隔符。配置为 `None` 只是没有显式代理；默认仍可能读取环境代理，强制直连是另一个显式选择。局部测试要隔离环境后验证这些分支，不改用户的系统设置。

**验的是被替换的能力，不只是适配器构造成功。** 代理迁移要看到请求真正经过代理；HTTPS 仅收到 CONNECT 不等于 TLS 请求成功。序列化迁移则要让消费者读取实际输出，而不是只比较类型或生成的结构。明确变化是有意默认、调用错误还是依赖缺陷后，才决定适配、保留当前版本或提交最小修复。

**依据与实做范围**：[HTTPX #3781](https://github.com/encode/httpx/issues/3781)； [0.28.1 代理用法](https://github.com/encode/httpx/blob/26d48e0634e6ee9cdc0533996db289ce4b430177/docs/advanced/proxies.md)、[Proxy 参数](https://github.com/encode/httpx/blob/26d48e0634e6ee9cdc0533996db289ce4b430177/httpx/_config.py)与[环境默认](https://github.com/encode/httpx/blob/26d48e0634e6ee9cdc0533996db289ce4b430177/httpx/_client.py)。本仓应用侧适配在真实 loopback HTTP 代理上通过五项消费者测试，含带证书验证的 HTTPS、认证、环境默认与 407；仅同步 Client／HTTP 代理，未验 SOCKS、异步、多平台或公开代理服务。未新增库 API，未测模型优劣；核实 2026-11-16。

**版本号本身不够，默认补与目标版本相符的用法证据。** LibEvoBench 比较提示版本与提供相关文档，独立的 Qiskit 研究也发现文档修复不能消除全部失败；据此保留运行检查。两者都不是当前完整 coding Agent 的胜负对照。

**依据**： Anthropic 的版本提示； [LibEvoBench](https://arxiv.org/html/2606.25402v1)、[独立 Qiskit 研究](https://arxiv.org/html/2607.04072v1)；核实 2026-10-22。

**取源实做**：[next-auth 固定发布包](../experiments/opensrc-ref-integrity/npm-source/README.md)已从真实 npm 入口取回并读到实现与类型，完成原用户的源码查阅目标；包内已有所需源码，无需先修辅助取源工具。该例支持上述版本核对原则，不代表认证运行通过。实测 2026-11-11。

### 2.8 在同一个错误上打转

✅ **先看重复的是错误思路，还是同一个运行故障。** 同样的失败数可能对应不同处置，先按阶段归因再决定修代码、查入口还是处理授权。

Terminal-Bench 的固定运行分析里，一次改错代码层，一次在工具调用前被安全拦截。Agent 应先把错误与实际读写／调用阶段对上，人再决定修代码、查入口还是处理授权；不要按总分归因给模型能力。

- 多次纠正后仍沿用错误思路：`/clear` 后用更具体的提示，保留“试过什么、为什么不行”；再要求列出可区分的假设，而非继续盲改。官方建议同一问题纠正超过两次、失败思路累积时清空重来；纠正次数是经验提示，不是故障诊断阈值，不能据此跳过输入与执行状态检查。
- 压缩后又被大输入撑满：按 [2.6](#26-越聊越笨上下文腐化与压缩丢失)缩小输入或启动负载，不能只反复清空。
- API／工具失败或测试不稳定：先查原错误、验证环境和已有执行结果；外部写入结果未知时，按 [20 §9](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)核对状态再重试。

**模型指出的“第一处错误”先当假设，不直接当回退点。** AgentDebugX 把诊断接到修复重跑；独立前缀续跑研究发现文本归因不一定对应成功概率下降。默认让 Agent 提出可区分原因的观察，人核目标行为后做最小修正；已有日志足够时不加诊断 Agent，新增诊断不能改变下一动作就停止叠加。

**UI 在加载途中出错、最终却正常时，先改观察时机。** 让 Agent 从原 URL 进入，在外部脚本执行前和数据返回前分别核对内容，再检查成功加载及失败恢复；不要继续只修终态样式或延长等待。人先定“此时应显示什么、是否允许旧内容、失败后如何继续”，具体阶段选择见 [23](23-browser-verification.md#首屏短暂失败先验过程再验终态)。已有阶段回归足够就不加服务；新录制若无法关联目标构建或重建原状态，撤回它作为验收依据，保留未验证结论。

<a id="p28-session-recording"></a>

**修会话录制故障时，同时保住“该采哪些”的约定。** 让 Agent 在现有回归中走会话管理器→轮转→触发→发送的真实调用链，既检查完整快照确实发出，也检查无交互、卸载与缓存上限分支；只写内部会话 ID 或看到回放 URL 不足以接收。人确认哪些被动访问应该记录，避免为补可观测性而扩大采集和费用。PostHog 的 Claude Code 辅助修复先解决轮转丢录制，后续又修无交互录制的计费行为；这个公开二改反例支持保留原采集策略，直到新旧两类断言共同成立。

<a id="p28-history-integrity"></a>

**告警仍在、后续操作却已成功时，区分当前健康与历史完整性。** 日志曾丢失且尚未补回，就保留用于选择反馈来源的丢失标记；需要显示恢复时，另设当前状态或调整提示，不在下一次成功后直接清零。Codex 的固定实现、恢复测试与用户报告支持这一修法选择；内存回退也可能舍弃旧历史。

<a id="p28-windows-launcher"></a>

**Windows 工具在命令启动前失败时，先查执行器，不继续改项目代码或提示词。** 若错误指向 MXC 启动器的卷枚举，先核实际执行的二进制、版本和工作目录。旧版 CLI 可升级到含修复的版本（已核 Codex CLI 0.171.0），再用同一入口、原工作目录和原沙箱权限重试一条无副作用的最小命令；另一终端成功不算验证。

**新版仍失败时，先读具体启动错误。** [0.171.0 的发布源码](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/mxc-sandbox/src/windows.rs#L95-L117)会从默认读取范围排除无关的网络卷，但保留策略或命令工作目录所在的共享盘，显式授权仍按原策略处理。继续核工作目录和显式授权，不为排错放宽权限、关闭沙箱或删除映射。这是 CLI 发布源码确认，未在 Windows 实跑，也不代表桌面端已用同一版本。

**依据**：[Terminal-Bench #2114](https://github.com/harbor-framework/terminal-bench/pull/2114#issuecomment-5879421239)、[AgentDebugX](https://arxiv.org/html/2607.18754v1)、[独立前缀续跑](https://arxiv.org/html/2610.17633v1)、[PostHog 二改反例](research/2026-10-13-browser-healing-outcomes.md#p56续补录制可用与采集策略分别验收)（2026-10-22 UTC+8）；
启动与纠偏：[告警与历史记录](research/2026-10-10-codex-continuity.md#恢复后告警当前可写与历史完整性)（2026-10-18 UTC+8）、[Windows 启动层补研](research/2026-10-10-codex-continuity.md#windows启动层补研卷枚举失败不等于命令被拒)（2026-10-16 UTC+8）、[Codex PR #54363](https://github.com/openai/codex/pull/54363) 与官方[纠偏建议](https://code.claude.com/docs/en/best-practices#course-correct-early-and-often)；核实 2026-10-22。

### 2.9 成本暴涨

**先按原因表定位成本去向，再决定删减、分流或设上限。**

| 原因 | 处理 |
|---|---|
| 子 Agent 滥用：同一任务拆给 2 个子 Agent，token 从 12.1 万涨到 51.3 万 | “只在并行或独立的工作流中使用子 Agent；单个文件的读取和顺序操作直接做” |
| 缓存命中下降 | 对照模型/effort、请求前缀、TTL 和代理/模板处理；Claude Code 当前统计入口与口径见 [02](02-models-and-cost.md#2-价格快照api-美元百万-token)，用量面板不能代替根因定位 |
| 指令文件、MCP 太多 | 先核实际加载与成本，删重复／失效指令，只保留当前任务有用的约定与连接，不按固定行数裁剪（见 [03](03-context-engineering.md)） |
| 循环不停 | Ralph 循环设最大迭代次数；托管预算按平台契约设置并留余量：Managed Agents 达限暂停新增模型请求，在途请求及其工具仍可超额，见 [16 §4.5](16-building-agents.md#45-安全与成本) |
| 大量读取或模式化生成占用主模型 | 问题明确且结果可检查时才评估轻量模型分流；包含 worker、重读与返工的总成本无收益就撤回，不能把调试当读文件杂活（见 [02](02-models-and-cost.md#3-订阅额度与成本控制)） |

**经过本地服务或兼容网关时，先定位哪一层改变了请求。** 对同一会话的相邻两次请求，核对客户端消息顺序、服务端规范化结果、模板渲染后的前缀，再对照后端实际缓存计数；只按自己能观察到的层定位。角色序列能缩小范围，完整前缀比较还需要内容；脱敏替换应稳定，避免自己制造差异。oMLX 的固定版本探测中，合成请求只追加 system 提醒，合法降级却把提醒合入开头，改变已有渲染文本；“没有换模型”不能排除这类原因。

探测使用上游测试替身；不能为提高缓存命中率随意把 system 降为 user、丢掉提醒或拆散 tool-call 配对。

#### 会话用量与速度不能混算

先按 [02](02-models-and-cost.md#31-查异常消耗ccusage-只补历史诊断)定位异常会话；ccusage 的 `--speed` 只选计价档，不测生成速度。Codex rollout 的可选计时/用量字段齐全时，可另算含思考、工具与等待的整轮平均 tok/s，ccusage 尚未解析计时字段。常规日志不含完整流式 delta，不能恢复纯生成速度；缺字段或 error/abort 不补零，TTFT 也不保证对应正文首 token。

**依据**： 子 Agent 成本案例； Anthropic 针对 Opus 4.6 的子 Agent 提示、Managed Agents 预算契约（见 [16 §4.5](16-building-agents.md#45-安全与成本)）； 缓存与指令排查、轻量模型分流选择； 2026-10-13（UTC+8）[oMLX 固定版本探测](research/2026-10-13-omlx-postmerge.md#7-云端独立执行相同测试与实际渲染路径)； [会话用量与速度口径](research/2026-10-13-session-usage-metrics.md#时间字段确实可以落盘但不是解码计时)；核实 2026-10-22。

### 2.10 破坏性操作

**先把权限、沙箱和可恢复性设好，再用提示补充。**

**处理**（环境边界优先，见 [10](10-security.md)）：
1. Agent 用的凭证**没有删除生产数据的权限**；生产环境和开发环境的凭证分开；
2. 沙箱和出网白名单；`permissions.deny` 拦截 `rm -rf`、`DROP`、`terraform destroy` 这类命令；
3. 一切可恢复：版本控制、数据库备份、可回滚的部署；
4. 提示层面：“改变系统状态之前，确认证据支持这个具体动作；**看起来像已知故障的信号，可能有别的原因**”。提示只是补充，不能代替前三条。

2025-07，Replit 的 AI Agent 删除了一家公司的生产数据库，CEO 公开道歉。

**依据**： [Replit 的 Agent 删除公司数据库](https://news.ycombinator.com/item?id=44646151)（2025-07）；核实 2026-10-22。

### 2.11 输出难读

**要求先说结果；长时间无人值守后的总结重新交代背景。**

- “**先说结果**：完成后的第一句话回答‘发生了什么’或‘发现了什么’；可读比简短更重要，靠选择内容来变短，而不是把句子压缩成碎片”；
- 长时间无人值守后的总结要“重新交代背景”：读者没看到中间过程，先说结果，再说需要他做的一两件事；
- 统一总结格式：**Blocked on me / Changed / Found**（模板已采用）。

**依据**： 总结写法；核实 2026-10-22。

### 2.12 正常请求被拒绝

✅ **先判断是哪一层拒绝，不要先改提示或换模型。** 保留客户端版本、原始错误和 request ID；不要把密钥或私人请求正文贴到公开 issue。

- **工具调用被权限／沙箱拒绝**：检查具体动作、路径与 `/permissions`，由有权的人决定是否授予必要权限；提示词不能改写客户端权限，不用改命令拼写或切换工具绕过。见 [10](10-security.md)。
- **API 返回 HTTP 错误或流式 error 事件**：先读错误类型、消息与响应头，不按状态码盲重试。400 除请求格式／内容错误，也可能是组织或 workspace 花费上限；402 查账单／支付，401／403 查身份和资源权限。429 可能是短期限流、月度花费上限或 Claude Code workspace 花费上限；月度上限型没有 `retry-after`，须恢复额度，退避无效。仅短期限流／临时 5xx 走有界退避；HTTP 200 后也可能出现流式 error。
- **确为模型拒答**：Claude API 的 `stop_reason: "refusal"` 与以上两类不同。先读 `stop_details`，澄清合法任务的目的与范围；不要把拒答自动判成误报。若请求要求披露完整内部推理，改为要求结论、证据或简短解释，而非反复换模型。

**兼容服务首请求返回工具 schema 错误，先查实际发送的工具定义。** 用相同客户端、提供方和最小纯文本复验，记实际部署与响应的 `param`，从所指字段查定义来自宿主还是扩展，不先改项目代码或提示。[Azure Foundry 使用者对照](https://github.com/openai/codex/issues/62753)：Windows 的 Codex CLI 0.171.0 在同一提供方上，6.1 Sol 能回答，6.2 Sol 首请求返回 400 `invalid_function_parameters`，嵌套 `js` 定义被拒，工具未执行。原配置仍有扩展，未确认来源或修复；2026-11-22 核原帖，未复跑该部署，不据此改官方渠道的模型选择。

**需要服务连续性时，再选对应回退机制。** Claude API 的拒答 `fallbacks` 与 Claude Code CLI 的 `--fallback-model` 不是同一触发器：前者处理分类器拒答，后者处理模型过载／不可用。先核接入平台、模型与请求特性支持，再按服务商允许的方式回退，并检查最终拒答状态与实际返回模型。

回退不能替代权限授权与内容安全要求；平台限制与反例见[研究记录](research/2026-10-12-development-conditions.md#拒绝诊断先区分权限模型与服务故障)。

**依据**： [权限机制](https://code.claude.com/docs/en/permissions#manage-permissions)、[错误契约](https://platform.claude.com/docs/en/api/errors)（2026-10-22）、[拒答处理](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback)、[API 回退](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback#server-side-fallback)、[CLI 参数](https://code.claude.com/docs/en/cli-reference#cli-flags)； 处理顺序、诊断建议与回退选择；核实 2026-10-22。

### 2.13 一次读取失败就判断整体不可用

✅ **先定位失败的是哪条路径，再判断缺不缺能力。** 检查当前环境实际提供的入口：能力未暴露就核支持范围；调用失败就查执行结果；目标页面返回错误就按页面信号处理。

抓取失败且没有明确访问禁令时，可用已有、受支持的正常公开 GET 或浏览器读取同一公开 URL，先确认结果确实包含所需正文；HTTP 200 或出现帖子 ID 不等于读到了完整内容，浏览器还可核对原文、刷新复测；遇登录、验证码或权限阻塞则按要求处理，不通过换身份、代理或提高权限绕过。单次失败只能落到该次抓取路径，不能写成“X 整体不可读”。

若任务已经产生外部副作用或涉及中断续接，继续按 [20](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)核对实际结果，不把“换一条读取路径”推广为重新发布、重新调度或重跑写入。

**依据**： 2026-10-15 [dot 云端现场观察](research/2026-10-12-development-conditions.md#dot-实际能力诊断公开网页读取的路径差异)：同一组 X 公开 URL 的抓取返回 403，Chrome 却直接读到原帖且刷新成功，未经过登录或验证码； 路径区分与浏览器复核； 外部副作用与中断续接；核实 2026-10-22。

### 2.14 静默失败（HTTP 200 / 绿灯却交付错误）：OTel GenAI 追踪定位与最小回归夹具闭环

**🧪 遇到「任务返回 HTTP 200 / 根状态 `OK`，但改动结果静默损坏或关键步骤未执行」时，先用确定性 OTel GenAI Span 规则定位首个根因 Span 并导出最小回归夹具，不要把几万字原始日志直接贴回 LLM 盲找。** 2025–2026 一手轨迹研究表明：TRAIL（`arXiv:2505.08638`）测得长上下文模型直接读轨迹定位根因 Span 的准确率仅约 **11%**；MAST（`arXiv:2612.05702v1`，1,642 条轨迹）指出主流多 Agent 框架失败率达 **41%–86.7%** 且 **41.77%** 源于规格与系统设计而非模型智商；`arXiv:2610.06163v1` 在 3,684 条通过测试的修复轨迹中检出 **95 例静默失败**。

- **闭环三步**：① 按 OpenTelemetry GenAI 语义约定——`invoke_agent` → `chat` / `execute_tool`，配合 `gen_ai.tool.name`、`call.id`、`finish_reasons`、`error.type`，须锁 SDK 版本、默认不采明文 Prompt——留存最小 Span；② 离线筛查 **4 类静默失败**：`TOOL_LOOP`、`STALE_CONTEXT_OVERWRITE`、`PARAMETER_HALLUCINATION`（`arXiv:2606.04990 §4.1`）与 `SWALLOWED_ERROR_FAKE_GREEN`（未恢复子错误、`length` 截断或 `passed_count == 0`）；③ 导出「根 Span + 前驱 + 首个故障 Span」最小回归夹具入 CI。
- **可选离线工具**：[`analyze_agent_trace.py`](../experiments/agent-trace-debugger-gate/analyze_agent_trace.py) 支持 OTel JSON/OTLP、Claude `stream-json`/项目会话、Codex `exec --json`、步骤 JSONL 与 `docs/22` 评估日志，配合 `--workspace` + `--cwd` 核验 Monorepo 路径并剥离 Vitest 文件汇总双计；末次单测勿拼接未装 linter 留下非零退出码，详见[五仓与真实轨迹实测](research/2026-12-18-monorepo-readiness-harness-cache-and-trace-oss-trial.md)。仅作结构防呆层，不能替代独立测试集。
- **未验证边界**：真实生产 OTLP Collector / `future-agi/traceAI` / GitHub Copilot Enterprise 遥测导出开销、在线 LLM 根因归因对比标为 **「未验证」**；二级转述的 Zylos 591 起事故/88% 统计未检出一手原帖，标为 **「未核实原帖」**。

**依据**： [arXiv:2606.04990（Execution Provenance）](https://arxiv.org/abs/2606.04990)、[arXiv:2612.05702v1（MAST/TRAIL 综述）](https://arxiv.org/html/2612.05702v1)、[arXiv:2610.06163v1（静默失败起源定位）](https://arxiv.org/html/2610.06163v1)、[GitHub Copilot OTel 参考](https://docs.github.com/en/copilot/reference/enterprise-administrators/opentelemetry-reference)、[future-agi/traceAI](https://github.com/future-agi/traceai) 与[本仓核查记录](research/2026-12-12-otel-genai-trace-debugging-and-silent-failure-audit.md)（核实 2026-12-12）。

### 2.15 跨会话记忆静默截断与规则污染（越用越“健忘”或反复回退旧方案）

**🧪 遇到「上周刚纠正过的约定在新会话反复失效，或 Agent 莫名回退到已废弃的旧库/旧路径」时，先审计自动记忆目录是否触发 200 行 / 25KB 静默截断或残留冲突旧笔记，不要继续往规则文件里叠更多强调句。**

- **排查三步**：① 检查 `MEMORY.md` 行数与字节数——超过 200 行或 25KB 时，按时间追加的尾部最新规则会被静默丢弃（终端无错误提示，见 `anthropics/claude-code#57574`）；② 扫描记忆目录中的已删除文件路径死链与疑似明文密钥；③ 排查同主题下的矛盾指令（如旧笔记写 `Always use X`、新笔记写 `Never use X`），直接删除被推翻的旧条目，并将硬性禁止项迁移到 `PreToolUse` Hook 或测试门禁。
- **可选离线工具**：[`experiments/agent-memory-rot-gate/check_memory_rot_gate.py`](../experiments/agent-memory-rot-gate/check_memory_rot_gate.py)——单份短 `MEMORY.md` 直接核行数与死链即可；多主题目录或 `--agent-docs` 修剪见 [03 §4.8](03-context-engineering.md#48-跨会话记忆腐化200-行25kb-静默截断与冲突消解)、[四仓实测](research/2026-12-18-monorepo-memory-ts-pbt-vitest-and-vram-oss-trial.md)与[核查记录](research/2026-12-12-agent-memory-rot-and-truncation-audit.md)，长周期多模型线上记忆准确率标 **「未验证」**。

**依据**： [Claude Code Memory 官方文档](https://code.claude.com/docs/en/memory)、[`anthropics/claude-code#57574`](https://github.com/anthropics/claude-code/issues/57574)、[MemDev-Bench（OpenReview）](https://openreview.net/forum?id=nyjeTpcRHY) 与[本仓核查记录](research/2026-12-12-agent-memory-rot-and-truncation-audit.md)（核实 2026-12-12）。

<a id="3-一份可以直接放进-claudemd-的防跑偏片段"></a>

## 3. 把防跑偏规则并入当前模板

用[模板的合并步骤](../templates/README.md#使用步骤)，把团队通用约定放进 [`AGENTS.md`](../templates/generic/AGENTS.md)，Claude Code 在 [`CLAUDE.md`](../templates/generic/CLAUDE.md) 用 `@AGENTS.md` 导入共用规则，专属约定单独写，不覆盖项目已有规则。验收区分本次检查、版本和范围仍适用的既有结果、未验证项，不强制同一汇报格式。

可机械执行的规则交给 Hook、lint 或测试，见[规则该放在哪一层](14-synthesis.md#72-这条规则该放在哪一层)；Agent 用错 API 时先按[§2.7](#27-api-幻觉和过时知识)核实际版本。

## 来源

以下为正文未逐一展开的检索入口与背景帖。

- Claude API 官方 Skill：`shared/model-migration.md`——Fable 5.1 的行为变化与提示调整、长时间运行的 Agent 建议、Opus 4.6 的子 Agent 提示
- [CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)
- [Chroma：Context Rot](https://research.trychroma.com/context-rot)
- Anthropic 工程博客：[Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering)（见 [08](08-multi-agent.md)）
