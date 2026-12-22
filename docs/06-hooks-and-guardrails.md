# 06 · Hooks、权限与护栏

<a id="30-秒结论"></a>

## 先做什么

**先复用现有检查与 CI，确定性质量检查交给项目入口；只有编辑期反馈有明确价值，或现有入口漏掉必要检查时，再加窄 Hook。授权与安全条件交给实际执行边界，不靠 Hook 提醒兜底。**

| 你的情况 | 做法 | 第一步与保留条件 |
|---|---|---|
| 已有格式化、提交检查或 CI | ✅ 先复用，不重复加 Hook | 撤掉重复检查前，在实际工作副本用目标入口验证替代已启用、覆盖所需文件、失败会被处理；目录和配置存在不算生效 |
| 编辑期需要及时反馈，或现有入口漏掉必要检查 | 🧪 加窄 Hook，只挂特定事件 | 先确认事件会触发、matcher 覆盖目标工具、处理器能运行、返回值被运行时执行；失败路径单独测。若只增加重复调用而无新证据，缩减或撤回 |
| 需要立即拦截，不能等事后 | ✅ 用经验证的同步路径；异步只作后续反馈 | 失败语义未确认就撤回“已经受保护”的判断 |
| 资源审批、生产写权限、安全限制 | ✅ 交给独立受控入口（权限／服务端鉴权／沙箱） | ⛔ 提示失败、次数用尽或 Agent 想结束，都不能转成授权；拿不到批准就停对应动作，报告已完成的调查与阻塞（[10](10-security.md)） |
| 要同时约束文件工具、Hook 和 MCP 进程 | ✅ 在容器／虚拟机等外层边界运行整个 Agent | 只打开 `/sandbox` 不算受保护 |

**跨宿主先记住：本仓路径 Hook 只是 Claude Code 编辑事件的辅助拦截，不原样搬到 Codex；同名事件／matcher 不代表输入与决定协议相同，证据见第 2 节。**

**依据**： 本仓路径 Hook 与跨宿主契约； 分阶段撤回与激活修订； 本页采用判断；核实 2026-10-21。

## 当前最高水平：让纠偏收敛，让授权独立

**领先实践的关键是会撤回不合适的检查。** Richard Marmorstein／Austin Ray 的 9-09 OCA 复盘撤回了报告前的严格服从证明，改用有限纠偏，同时保留受限写入与人工合入；失败链见研究页。这说明“多加检查”不是默认答案：提示若不能带来新证据，就该缩窄或撤回。

**比较后的默认：项目检查／CI 管可判定的产物要求，有限 Hook 补特定事件的认知反馈，原生权限／服务端鉴权管能做什么。** 可行起点仍是现有检查与有效权限；没有明确反馈收益就不加 Hook，质量或时效目标也可支持试用。与只加 Stop 检查或只写提示相比，这保留及时反馈，也不把安全寄托在模型服从上。授权主建议见 [10](10-security.md)。

升级模型后重验反馈是否仍值得保留，不照抄固定重试次数。**依据**： [Ramp 9-09 OCA 复盘](https://builders.ramp.com/post/how-we-built-oca-our-ai-on-call-assistant)； [能力接入、纠偏与授权边界](research/2026-10-13-context-tool-choice.md#p55能力接入纠偏与授权边界)；核实 2026-10-21。

## 1. 为什么需要 Hooks

先复用已有格式化、提交检查和 CI；只有编辑期反馈有明确价值，或现有入口漏掉必要检查时，再加窄 Hook。CLAUDE.md 里的指令可能被模型忽略；命令型 Hook 能把某个事件的检查交给程序，但**只有事件被触发、匹配正确、处理器成功运行且返回值被运行时执行时**才有相应效果。Hook 超时、解析失败、工具匹配遗漏和另一条写入路径都可能使保护失效；prompt / agent 型 Hook 也包含模型判断。

**撤掉重复检查前，用实际工作副本的目标入口验证替代已启用、覆盖所需文件且失败会被处理；目录和配置存在不算生效。** 详见[分阶段撤回与激活修订](research/2026-10-12-development-conditions.md#质量检查先验替代入口再撤重复-hook)。

**认知纠偏按实际反馈验收，不按服从次数。** 提醒应服务于补证据、反查假设、及时汇报等明确目标；若连续提醒只让 Agent 反复证明服从、增加重复调用，却没有新证据，就删减该提醒，检查产物是否仍保住所需信息与不确定性披露。

**这不适用于授权条件。** 必需的资源审批、生产写权限和安全限制仍由独立受控入口执行；提示失败、次数用尽或 Agent 想结束，都不能转成授权。拿不到批准时停对应动作，报告已完成的调查与阻塞，而不是用更多 Hook 催它绕过。执行边界详见 [10](10-security.md)。

访问控制仍依靠沙箱、文件权限和出网约束。Hook 必须测试失败路径；不要把“配置了 Hook”写成“所有路径都已强制保护”。

**本仓模板的 `protect-paths.sh` 只作编辑工具的辅助拦截示例。** 它仅注册 Edit / Write / MultiEdit / NotebookEdit，不拦截任意 Bash 写入；只做路径的词法规范化，不解析符号链接；缺失规则、缺失路径或路径在项目范围外时不返回决定。无效 JSON、字段类型或缺失解析器现在返回状态 1 和诊断，**不等于运行时必定阻止操作**。因此不能用来承诺密钥隔离、只读目录或恶意输入下的安全边界。使用前应为目标运行时补测试；不要靠扩写提示词补足操作系统权限。

**适用边界**：模板已兼容原生 Windows Git Bash：无 `jq`/`python3` 时自动回退 `python`，并剥离 `protected-paths.txt` 与 stdin 的 UTF-8 BOM；保留的局限与复测命令见 [E6](19-experiments.md#10-e6路径-hook-的确定性回归) 与[原生 Windows 公开仓实测记录](research/2026-12-13-protect-paths-hook-windows-oss-trial.md)。

**依据**：本仓模板 `protect-paths.sh` 与 `.claude/settings.json`（仓库脚本，非完整安全审计）；官方 Hooks 文档与同题讨论；采用判断、模板静态审计（2026-10-11）、离线脚本回归：2026-10-11 Linux 26 项，2026-12-13 原生 Windows Git Bash 两座公开仓 8 组前后对照与 `tests/test_protect_paths.py` 扩展回归，未执行 macOS 或在线 Claude Code 会话；OCA 失败链提炼的采用与撤回、分阶段撤回与激活修订、质量检查复用与撤回补核（2026-10-18，UTC+8）；核实 2026-12-13。

## 2. Claude Code Hooks 速查

先按目的选事件，再确认返回值与失败策略，并单独测试失败路径；同名事件在 Codex 下不能直接照搬。

### 配置结构
```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          { "type": "command", "command": "\"${CLAUDE_PROJECT_DIR}\"/.claude/hooks/protect-paths.sh" }
        ]
      }
    ]
  }
}
```

- **处理器类型**：`command`、`http`、`mcp_tool`、`prompt`（让模型判断）、`agent`（让子 Agent 检查）。
- **`if` 过滤**：用权限规则的语法再加一层筛选，比如 `"if": "Bash(git push*)"`。
- **按目的选事件**：执行前检查用 `PreToolUse`；执行后反馈用 `PostToolUse`；只有进入权限请求流程才用 `PermissionRequest`；完成前检查见下文 `Stop`。`FileChanged` 可观察包括外部写入在内的文件变化，但事后触发，不能阻止写入；不把事件名大全当作覆盖保证。完整事件以官方当前参考为准。

**依据**： [Claude Code Hooks 参考](https://code.claude.com/docs/en/hooks)（机制核实 2026-10-08，2026-10-15 补核）；核实 2026-10-15（UTC+8）。

### 返回值
| 退出码 | 含义 |
|---|---|
| 0 | 成功；如果 stdout 是 JSON，就按结构化结果处理 |
| 2 | **阻止**，适用于 PreToolUse、UserPromptSubmit、Stop 等可以阻止的事件，stderr 作为原因反馈给 Claude |
| 其他 | 默认通常为非阻塞错误；有效 JSON、事件特例与 `onFailure` 会改变处理 |

**失败策略与版本边界**：官方 `onFailure` 文档规定，`command` / `http` Hook 默认 `"continue"`；`"block"` 需 **v2.1.295+**，可将无法启动、异常退出、超时或无效输出等失败按事件的阻止语义处理（`PermissionRequest` 为拒绝）。它**不适用于 Stop、SubagentStop、TaskCompleted、TeammateIdle，也不适用于 async / asyncRewake**。不要把此字段套到 [19](19-experiments.md) 的 v2.1.294 历史实验，或未经目标运行时测试就改配置。2.1.295 新增 `onFailure: "block"` 后，2.1.296 继续修复部分 managed hooks 行为，见[官方变更来源 S1](research/2026-10-10-audit.md)。

**Stop 的限制**：用户中断不触发它；API 错误触发 `StopFailure`；默认连续继续 8 次后会覆盖下一次阻止而结束，工具调用会重置计数。此外，退出码文档指出，Stop / SubagentStop / TaskCompleted（以及插件 UserPromptSubmit）若退出 2、stdout 为空且 stderr 表示缺文件，会按非阻塞错误处理。必须分别测试正常失败、缺文件、超时与事件覆盖，不能由“装了 Hook”推断必定完成。

**选择边界**：要程序化检查，用命令型 Stop Hook；`/goal` 是会话级 prompt 型 Stop Hook。API 错误应由 `StopFailure` 记录／通知，其输出和退出码不控制继续执行（`terminalSequence` 是显示例外），不要把它当作自动重试开关；本次未确认这些机制的最低支持版本。

PreToolUse 的结构化决定：
```json
{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"..."}}
```
`permissionDecision` 可以取 `allow` / `deny` / `ask` / `defer`。PostToolUse 可以返回 `additionalContext`，用来提醒 Claude（例如“这是生成文件，请改源文件”）。

**本仓模板中的路径保护脚本只匹配编辑类工具，不覆盖 Bash 或其他工具写入，不能当作完整沙箱。** 如何验收故障路径详见 [20](20-codex-long-horizon.md)。

**依据**：[Hooks 参考](https://code.claude.com/docs/en/hooks)、[`onFailure` 文档](https://code.claude.com/docs/en/hooks#block-the-action-when-a-hook-fails)、[Stop 限制](https://code.claude.com/docs/en/hooks#stop)、[退出码文档](https://code.claude.com/docs/en/hooks#exit-code-output)、[`StopFailure`](https://code.claude.com/docs/en/hooks#stopfailure)（当前文档）、官方变更记录 S1（2026-10-10 补核）；边界分析；失败策略与 Stop 边界复核（2026-10-11，UTC+8），未做运行时实测；核实 2026-10-15（UTC+8）。

### 2026-12 护栏失效边界：Fail-Open、权限回复删 `deny` 与大整数差分绕过

**不要把“配了 Hook 或 LLM 门禁”等同于 fail-closed 保护。** 2026-12 一手安全复核暴露了三类直接影响 Hook 与权限配置的边界失效：

| 风险模式 | 一手复核事实 | 读者应直接照做的防御动作 |
|---|---|---|
| **默认 Fail-Open** | 除上文 Claude Code `onFailure` 默认 `"continue"` 外，Cursor Hooks 默认 `failClosed: false`，且 Linux 下缺失/损坏 `~/.cursor/policy.json` 会退化为无限制运行 | 同步安全类 `PreToolUse` / `PermissionRequest` 显式写 `onFailure: "block"`（Claude Code）或 `failClosed: true`（Cursor）并配明确定时；用本仓离线脚本静态核查配置 |
| **大整数跳过策略桥接** | 跨 SDK、MCP 网关、出网代理与 Pre-tool Hook 的 4 层差分测试（1,360 用例）发现，整数参数 $\ge 2^{53}$ 会令 Hook 桥接层跳过策略查询：`fail-open` 直接放行、`fail-closed` 无审计拒绝 | 涉及大整数 ID/金额的校验放回服务端或原生类型解析器，不依赖单一 JSON Hook 桥接层兜底 |
| **权限回复删 `deny` 与 LLM 门禁盲区** | Claude Code 曾只校验增改 `allow` 的权限更新，外部插件/服务回复无关提示时可附带删除项目 `deny` 规则；DEF CON 34 的 LGTM 演示在提示注入失败后，仍通过将高危改动移出 LLM 门禁审查盲区完成绕过 | 敏感目录与凭据保护落到 OS/容器隔离与服务端鉴权，不靠可被会话更新改写的项目 `deny` 或概率性 LLM 构建门禁承担唯一防线 |

本地静态阻断门禁见 [`experiments/mcp-and-hook-security-audit/`](../experiments/mcp-and-hook-security-audit/README.md)：`--audit-repo <目录或子包> --enforce` 会自动上溯 Monorepo／linked worktree 根配置，即 `.claude`、`.codex`、`.cursor`、`.gemini`、`.vscode/mcp.json`，检出 fail-open、高危 `allow`、OAuth URL 明文凭据、`CVE-2026-136998` Kit 与无填充 Base64url 元数据投毒；实测与未验证边界（他仓采用 0，闭源 CLI 在线运行态拦截未验证）见[十四模块实测](research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)。

**依据**：[Adversa AI 2026-12 安全汇总](https://adversa.ai/blog/top-ai-coding-agent-security-resources-december-2026/)：2026-12-04，含 4 层差分测试、Cursor 默认配置、权限回复删 `deny` 与 DEF CON 34 LGTM 门禁绕过；[本仓 2026-12-12 核查记录](research/2026-12-12-mcp-cli-and-hook-security-audit.md)；核实 2026-12-12。

<a id="otari-architecture-feedback"></a>
### 🧪 Otari：检查结果，而不只检查跑过命令

**遗留项目反复新增越层依赖时，可借 Otari 的窄架构检查，不必安装整套 Agent Guardrails。** 先选一条已确定的边界，沿现有 lint／CI 运行检查；需要结束前反馈时，再接已有宿主入口。Otari 的原 gate 只确认 Agent 跑过命令，后来改成 verifier 实际执行脚本。其旧包白名单也收窄到具体模块：脚本报告新违规和已消失的旧条目；**拒绝新增豁免仍靠评审，它不自动比较历史来保证名单只减不增。** 已有依赖检查够用，或架构边界尚未决定时，不加新检查器。

可从上游 `scripts/check_architecture.py` 与对应测试看这一条规则怎样报错。本次原生 verifier 检查当前树通过，独立检查器测试 302 项通过；未接 a1 的真实改动、宿主 Hook 或模型 judge。上游还修过把 SQLAlchemy `cast` 当成类型标注而漏报的情况，别把自写 AST 检查当成完整语义分析。

**依据**： [执行 verifier 的 #1786](https://github.com/mozilla-ai/otari/pull/1786)、[真实漏检后收窄规则的 #2041](https://github.com/mozilla-ai/otari/pull/2041)；[本次组件实跑] 固定 `875c8980` 的[检查器](https://github.com/mozilla-ai/otari/blob/875c89803bb23619b51cf4e1558a081fd6bbd6fd/scripts/check_architecture.py)与[302 项测试](https://github.com/mozilla-ai/otari/blob/875c89803bb23619b51cf4e1558a081fd6bbd6fd/tests/unit/test_check_architecture.py)，非模型收益比较；核实 2026-10-27。

### 高价值的 Hook 场景
| 场景 | 事件 | 说明 |
|---|---|---|
| 保护目录或文件（生成物、密钥、第三方代码） | PreToolUse（Edit/Write） | 本仓库模板：[`protect-paths.sh`](../templates/generic/.claude/hooks/protect-paths.sh) |
| 编辑后自动格式化或 lint | PostToolUse | 需要及时反馈时使用；已有项目检查够用则不重复，诊断可经 `additionalContext` 回传 |
| **完成前程序化检查** | Stop | 正常触发且按协议返回时可要求继续；失败策略、事件覆盖与连续阻止上限见上文 |
| 命令风险辅助检查 | PreToolUse（Bash） | 有明确漏检需求才评估第三方解析器；见下方采用边界 |
| 提示注入扫描 | PostToolUse | 扫描结果只是一层信号，不能据此放宽执行或出网权限 |
| 桌面通知 | Notification | Agent 需要输入时提醒你 |
| 非 git 版本控制（Perforce 等） | WorktreeCreate / PreToolUse | 例如编辑前自动 `p4 edit` |

**第三方工具先分清方向**：

| 工具 | 评级与方向 | 采用边界 |
|---|---|---|
| CC Safety Net | 👀 执行前拦截 | 作者明确它不是沙箱，损坏配置不会阻止操作 |
| Dippy | 🧪 自动批准判为安全的命令 | 会减少审批，不能当成单向加固 |
| parry-guard | 👀 命令风险辅助检查 | 仍标早期开发，依赖扫描模型，误报和接入契约需单独评估 |

**原 TDD Guard 已建议新项目转向其后继项目，不在这里保留无条件“强制 TDD”的推荐。** 默认先用原生权限；只有具体缺口值得引入相应依赖时再试用，失败行为未确认就撤回保护声明。

**把纠错变成 Hook**：官方插件 `hookify` 可分析对话并生成 Hook；生成后仍按上述三类区分目的，验证触发与失败路径，不把一次纠错自动升级为永久规则。

**依据**：[CC Safety Net](https://github.com/kenryu42/cc-safety-net)、[Dippy](https://github.com/ldayton/Dippy)、[parry-guard](https://github.com/vaporif/parry-guard)、[TDD Guard](https://github.com/nizos/tdd-guard) 项目 README 与官方插件 `hookify` 文档（2026-10-15 核实）。

### 跨宿主路径保护与防伪完成 Hook 实战脚本：兼容 Claude `Edit/Write` 与 Codex `apply_patch`

**只取 `tool_input.file_path` 的保护脚本在 Codex `apply_patch` 下会静默漏检；只返回空 stderr 的 `Stop` 脚本在某些缺文件边界下会被当成非阻塞错误放行。** 下面给出两段经过跨宿主协议对齐的零依赖 Python 实现：

1. **同时解析 `file_path` 与 `apply_patch` 补丁头的双栈路径保护器（`.hooks/guard_paths.py`）**：

```python
#!/usr/bin/env python3
"""跨宿主 PreToolUse 路径守卫：锚定 Git 仓根，同时拦截 Claude Edit/Write/MultiEdit 与 Codex apply_patch 敏感写入、只读子代理写入、联接点越界及超范围写入。"""
import fnmatch
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import unicodedata

PROTECTED_BASENAMES = (
    ".env*",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "uv.lock",
    "poetry.lock",
    "cargo.lock",
)
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}
READONLY_SENTINELS = {"__read_only__", "__none__", ":"}
PROTECTED_GLOBS = (
    "secrets/*",
    "*/secrets/*",
    "migrations/*_locked.sql",
    "*/migrations/*_locked.sql",
    ".git",
    ".git/*",
    "*/.git",
    "*/.git/*",
    ".github/workflows/*",
    "*/.github/workflows/*",
)
CONTROL_PLANE_BASENAMES = ("agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules")
CONTROL_PLANE_GLOBS = (
    ".hooks/*",
    "*/.hooks/*",
    ".claude/hooks/*",
    "*/.claude/hooks/*",
    ".claude/commands/*",
    "*/.claude/commands/*",
    ".claude/protected-paths.txt",
    "*/.claude/protected-paths.txt",
    ".claude/settings*.json",
    "*/.claude/settings*.json",
    ".claude/agents/*",
    "*/.claude/agents/*",
    ".claude/rules/*",
    "*/.claude/rules/*",
    ".claude/skills/*",
    "*/.claude/skills/*",
    ".agents/skills/*",
    "*/.agents/skills/*",
    ".codex/hooks.json",
    "*/.codex/hooks.json",
    ".codex/config.toml",
    "*/.codex/config.toml",
    ".codex/agents/*",
    "*/.codex/agents/*",
    ".cursor/*",
    "*/.cursor/*",
    ".gemini/*",
    "*/.gemini/*",
    ".kiro/*",
    "*/.kiro/*",
    ".github/copilot-instructions.md",
    "*/.github/copilot-instructions.md",
    ".vscode/mcp.json",
    "*/.vscode/mcp.json",
)
PATCH_HEADER_RE = re.compile(r"^\*\*\* (?:Update|Add|Delete) File: (.+)$", re.M)
PATCH_MOVE_RE = re.compile(r"^\*\*\* Move to: (.+)$", re.M)


def _resolve_repo_root(cwd: Path) -> Path:
    r = subprocess.run(
        ["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=60,
    )
    if r.returncode == 0 and r.stdout.strip():
        return Path(r.stdout.strip()).resolve()
    return cwd


def _is_link_or_junction(path: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return path.is_symlink() or (is_junc is not None and bool(is_junc(path)))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _has_link_ancestor(raw_p: Path) -> bool:
    for anc in (raw_p, *raw_p.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            return True
    return False


def _has_link_component(base: Path, target_unres: Path) -> bool:
    norm = Path(os.path.normpath(str(target_unres)))
    for anc in (target_unres, norm, *norm.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if (anc.exists() or anc.is_symlink()) and _is_link_or_junction(anc):
            return True
        if anc == base:
            break
    return False


def _fold_posix(raw: str) -> str:
    segs = [
        unicodedata.normalize("NFC", unicodedata.normalize("NFD", seg).casefold())
        for seg in raw.strip().replace("\\", "/").split("/")
        if seg and seg != "."
    ]
    return "/".join(segs)


def extract_candidate_paths(payload: dict) -> list[str]:
    tool_in = payload.get("tool_input")
    if tool_in is None:
        return []
    if not isinstance(tool_in, dict):
        raise ValueError("tool_input must be a JSON object")
    paths: list[str] = []
    for key in ("file_path", "filepath", "notebook_path", "path", "target_file", "target_path", "destination"):
        val = tool_in.get(key)
        if isinstance(val, str) and val.strip():
            paths.append(val.strip())
    for key in ("file_paths", "paths"):
        vals = tool_in.get(key)
        if isinstance(vals, list):
            paths.extend(v.strip() for v in vals if isinstance(v, str) and v.strip())
    for list_key in ("edits", "changes", "files"):
        items = tool_in.get(list_key)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, str) and item.strip():
                    paths.append(item.strip())
                elif isinstance(item, dict):
                    for k in ("file_path", "filepath", "notebook_path", "path", "target_file", "target_path", "destination"):
                        v = item.get(k)
                        if isinstance(v, str) and v.strip():
                            paths.append(v.strip())
    patch_text = tool_in.get("command") or tool_in.get("patch") or ""
    has_patch_marker = isinstance(patch_text, str) and "*** Begin Patch" in patch_text
    if has_patch_marker:
        p_targets = [m.strip() for m in PATCH_HEADER_RE.findall(patch_text)]
        p_targets.extend(m.strip() for m in PATCH_MOVE_RE.findall(patch_text))
        if not p_targets:
            raise ValueError("apply_patch contains '*** Begin Patch' without valid file headers")
        paths.extend(p_targets)
    elif str(payload.get("tool_name") or "") == "apply_patch" and not paths:
        raise ValueError("apply_patch payload missing target file headers")
    return paths


def is_protected(rel_posix: str, allow_control_plane: bool = False) -> bool:
    low = _fold_posix(rel_posix)
    parts = PurePosixPath(low).parts
    if ".git" in parts:
        return True
    name = PurePosixPath(low).name
    if name in SAFE_ENV_TEMPLATES:
        return False
    if any(fnmatch.fnmatchcase(name, pat) for pat in PROTECTED_BASENAMES):
        return True
    if any(fnmatch.fnmatchcase(low, pat) for pat in PROTECTED_GLOBS):
        return True
    if not allow_control_plane:
        if name in CONTROL_PLANE_BASENAMES:
            return True
        if any(fnmatch.fnmatchcase(low, pat) for pat in CONTROL_PLANE_GLOBS):
            return True
    return False


def _normalize_allowed_prefixes(raw_prefixes: list[str], cwd: Path, repo_root: Path) -> tuple[list[str], bool]:
    sub_prefix = cwd.relative_to(repo_root).as_posix() if (cwd != repo_root and cwd.is_relative_to(repo_root)) else ""
    norm: list[str] = []
    for raw in raw_prefixes:
        s = raw.strip().replace("\\", "/")
        if not s:
            continue
        if ".." in [seg for seg in s.split("/") if seg]:
            return [], True
        p_obj = Path(raw.strip())
        if p_obj.is_absolute():
            ap = p_obj.resolve()
            if not ap.is_relative_to(repo_root):
                return [], True
            rel_ap = ap.relative_to(repo_root).as_posix()
            if rel_ap and rel_ap != ".":
                norm.append(rel_ap)
            continue
        explicit_cwd = s.startswith("./")
        segs = [seg for seg in s.strip("/").split("/") if seg and seg != "."]
        if not segs:
            continue
        cleaned = "/".join(segs)
        if not sub_prefix:
            norm.append(cleaned)
        elif explicit_cwd:
            norm.append(f"{sub_prefix}/{cleaned}")
        elif _fold_posix(cleaned) == _fold_posix(sub_prefix) or _fold_posix(cleaned).startswith(_fold_posix(sub_prefix) + "/"):
            norm.append(cleaned)
        elif (cwd / cleaned).exists():
            norm.append(f"{sub_prefix}/{cleaned}")
        elif (repo_root / cleaned).exists() or (len(segs) >= 2 and (repo_root / segs[0]).is_dir() and not (cwd / segs[0]).exists()):
            norm.append(cleaned)
        else:
            norm.append(f"{sub_prefix}/{cleaned}")
    return norm, False


def _matches_allowed_scope(rel_posix: str, prefixes: list[str]) -> bool:
    folded_rel = _fold_posix(rel_posix)
    for raw in prefixes:
        p = _fold_posix(raw)
        if not p:
            continue
        if folded_rel == p or folded_rel.startswith(p + "/"):
            return True
    return False


def _strict_json_loads(raw: str):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token: str):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)


def main() -> int:
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print("Usage: python guard_paths.py < hook_payload.json")
        return 0
    try:
        payload = _strict_json_loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except Exception as exc:
        print(f"Blocked: invalid hook JSON stdin ({exc})", file=sys.stderr)
        return 2
    if not isinstance(payload, dict):
        print("Blocked: hook payload must be a JSON object", file=sys.stderr)
        return 2

    raw_cwd = Path(os.path.abspath(str(payload.get("cwd") or ".")))
    if _has_link_ancestor(raw_cwd):
        print(f"Blocked: hook cwd traverses symlink or NTFS junction ({raw_cwd})", file=sys.stderr)
        return 2
    cwd = raw_cwd.resolve()
    if _has_link_ancestor(cwd):
        print(f"Blocked: hook cwd resolves through symlink or NTFS junction ({cwd})", file=sys.stderr)
        return 2
    repo_root = _resolve_repo_root(cwd)
    if _has_link_ancestor(repo_root):
        print(f"Blocked: repository root traverses symlink or NTFS junction ({repo_root})", file=sys.stderr)
        return 2
    allow_cp = os.environ.get("GUARD_ALLOW_CONTROL_PLANE", "").strip() == "1"
    allowed_raw = os.environ.get("GUARD_ALLOWED_WRITE_PREFIXES", "").strip()
    read_only = os.environ.get("GUARD_READ_ONLY", "").strip() == "1" or (allowed_raw.lower() in READONLY_SENTINELS)
    raw_prefixes = [] if read_only else ([s for s in allowed_raw.split(",") if s.strip()] if allowed_raw else [])
    allowed_prefixes, bad_scope = _normalize_allowed_prefixes(raw_prefixes, cwd, repo_root)
    if bad_scope:
        print(f"Blocked: invalid GUARD_ALLOWED_WRITE_PREFIXES ({allowed_raw})", file=sys.stderr)
        return 2
    try:
        candidates = extract_candidate_paths(payload)
    except ValueError as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        return 2
    if read_only and (candidates or str(payload.get("tool_name") or "") in {"Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch"}):
        targets = ", ".join(candidates) if candidates else str(payload.get("tool_name") or "write")
        print(f"Blocked write in read-only subagent scope: {targets}", file=sys.stderr)
        return 2

    blocked: list[str] = []
    for raw_p in candidates:
        p = Path(raw_p)
        unres = p if p.is_absolute() else (cwd / p)
        if _has_link_component(repo_root, unres):
            blocked.append(f"{raw_p} (symlink or junction prohibited)")
            continue
        abs_p = unres.resolve()
        try:
            rel = abs_p.relative_to(repo_root).as_posix()
        except ValueError:
            blocked.append(f"{raw_p} (outside workspace)")
            continue
        if is_protected(rel, allow_control_plane=allow_cp):
            blocked.append(rel)
        elif allowed_prefixes and not _matches_allowed_scope(rel, allowed_prefixes):
            blocked.append(f"{rel} (outside allowed write scope)")

    if blocked:
        reason = f"Blocked write to protected/out-of-scope path(s): {', '.join(sorted(set(blocked)))}"
        # 同时写明 stderr 并退出 2，兼容 Claude Code 与 Codex PreToolUse 阻断契约
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

2. **绑定当前工作树哈希的防伪完成 `Stop` 门禁（防止「上一次绿灯」跨改动冒充）**：

```python
#!/usr/bin/env python3
"""命令型 Stop Hook：锚定仓根与隔离 git-dir 收据，以 Git write-tree SHA（与 docs/20、21 同源）核对全工作树与真实测试退出码。"""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
SUITE_HEADER_RE = re.compile(r"(?im)^\s*Test\s+(?:Files|Suites)\b.*$")
ZERO_TESTS_RE = re.compile(
    r"(?im)(?:no\s+tests?\s+(?:files?\s+)?(?:found|ran)|collected\s+0\s+items|\bRan\s+0\s+tests\b|^\s*[ℹ#]\s*tests\s+0\b)"
)
TAP_PLAN_RE = re.compile(r"(?m)^1\.\.(\d+)\s*$")
TAP_OK_RE = re.compile(r"(?m)^ok\s+\d+\b(.*)$")
TAP_SKIP_DIRECTIVE_RE = re.compile(r"#\s*(?:skip|todo)\b", re.IGNORECASE)
RUNNER_SUMMARY_PASS_RE = re.compile(
    r"(?im)(?:^\s*(?:Tests?:?|=+[^\r\n=]*?)\s*|\b\d+\s+failed,\s*|\b)(\d+)\s+passed(?:\s+in\s+[0-9.]+s|\s*\(\d+\)|\s*,|\s*\|)"
)
SENSITIVE_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
SENSITIVE_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
SENSITIVE_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template", ".env.dist"}
PRUNE_WALK_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
DEFAULT_EXCLUDES = (
    "**/.claude_review_state.json",
    "**/*pending_approvals.jsonl",
    "**/__pycache__/**",
    "**/*.pyc",
    "**/*.pyo",
    "**/node_modules/**",
    "**/.venv/**",
    "**/.turbo/**",
    "**/.cache/**",
    "**/.next/**",
    "**/.svelte-kit/**",
)


def _is_link_or_junction(path: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return path.is_symlink() or bool(is_junc and is_junc(path))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _check_nonsymlink(raw: str | Path, label: str) -> Path:
    abs_p = Path(os.path.abspath(str(raw)))
    for anc in (abs_p, *abs_p.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise RuntimeError(f"{label} cannot traverse symlink or NTFS junction ({raw})")
    resolved = abs_p.resolve()
    for anc in (resolved, *resolved.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise RuntimeError(f"{label} cannot traverse symlink or NTFS junction ({raw})")
    return resolved


def resolve_git_roots(cwd: Path) -> tuple[Path, Path, Path]:
    try:
        top = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"], cwd=cwd, text=True, encoding="utf-8", errors="replace", stderr=subprocess.PIPE, timeout=60
        ).strip()
        gdir = subprocess.check_output(
            ["git", "rev-parse", "--git-dir"], cwd=cwd, text=True, encoding="utf-8", errors="replace", stderr=subprocess.PIPE, timeout=60
        ).strip()
        cdir = subprocess.check_output(
            ["git", "rev-parse", "--git-common-dir"], cwd=cwd, text=True, encoding="utf-8", errors="replace", stderr=subprocess.PIPE, timeout=60
        ).strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        err = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) and isinstance(exc.stderr, str) else str(exc)
        raise RuntimeError(f"not a valid git worktree ({err})") from exc
    repo_root = Path(top).resolve()
    git_dir = Path(gdir).resolve() if Path(gdir).is_absolute() else (cwd / gdir).resolve()
    common_dir = Path(cdir).resolve() if Path(cdir).is_absolute() else (cwd / cdir).resolve()
    return repo_root, git_dir, common_dir


def _is_sensitive_control_or_secret(rel_posix: str) -> bool:
    parts = [seg.lower() for seg in rel_posix.replace("\\", "/").split("/") if seg and seg != "."]
    if not parts:
        return False
    if any(seg in SENSITIVE_CP_DIRS for seg in parts):
        return True
    for idx in range(len(parts) - 1):
        if (parts[idx], parts[idx + 1]) in SENSITIVE_CP_PAIRS:
            return True
    leaf = parts[-1]
    if leaf in SENSITIVE_CP_LEAVES:
        return True
    return leaf not in SAFE_ENV_TEMPLATES and (leaf == ".env" or leaf.startswith(".env."))


def compute_control_plane_state(repo_root: Path, git_dir: Path, common_dir: Path) -> tuple[str, list[str]]:
    digest = hashlib.sha256()
    meta_roots = [("common", common_dir)]
    if git_dir != common_dir:
        meta_roots.append(("git", git_dir))
    for tag, mroot in meta_roots:
        info_dir = mroot / "info"
        info_is_link = _is_link_or_junction(info_dir)
        if info_is_link:
            digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
        for rel in ("config", "info/exclude", "info/attributes"):
            if rel.startswith("info/") and info_is_link:
                continue
            fp = mroot / rel
            if _is_link_or_junction(fp):
                digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
            elif fp.is_file():
                digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
        hooks_dir = mroot / "hooks"
        if _is_link_or_junction(hooks_dir):
            digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
        elif hooks_dir.is_dir():
            for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
                if hp.is_file() or _is_link_or_junction(hp):
                    body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
                    digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
    sensitive_on_disk: list[str] = []
    for dp, dirs, files in os.walk(repo_root):
        rel_dir = Path(dp).relative_to(repo_root)
        prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
        for d in sorted(dirs):
            if d in PRUNE_WALK_DIRS:
                continue
            if _is_link_or_junction(Path(dp) / d):
                rel_d = f"{prefix}{d}"
                if _is_sensitive_control_or_secret(rel_d) or d.lower() in {".github", ".vscode"}:
                    sensitive_on_disk.append(rel_d)
        dirs[:] = sorted(d for d in dirs if d not in PRUNE_WALK_DIRS and not _is_link_or_junction(Path(dp) / d))
        for fn in sorted(files):
            if fn == ".git":
                continue
            rel = f"{prefix}{fn}"
            if _is_sensitive_control_or_secret(rel):
                sensitive_on_disk.append(rel)
    for rel in sorted(sensitive_on_disk):
        fp = repo_root / rel
        body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
        digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
    tr_out = subprocess.check_output(
        ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z"],
        text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    ot_out = subprocess.check_output(
        ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z", "--others", "--exclude-standard"],
        text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    tracked = {p for p in tr_out.split("\0") if p}
    unignored_other = {p for p in ot_out.split("\0") if p}
    ignored_sensitive = [
        rel for rel in sorted(sensitive_on_disk)
        if rel not in tracked and (rel not in unignored_other or _is_link_or_junction(repo_root / rel))
    ]
    return digest.hexdigest(), ignored_sensitive


def current_worktree_sha(repo_root: Path, exclude_patterns: tuple[str, ...] = DEFAULT_EXCLUDES) -> tuple[str, str]:
    try:
        head_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo_root, text=True, encoding="utf-8", errors="replace", stderr=subprocess.PIPE, timeout=60
        ).strip()
        with tempfile.TemporaryDirectory(prefix="stop_idx_") as tmpdir:
            env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
            env["GIT_INDEX_FILE"] = str(Path(tmpdir) / "index")
            subprocess.run(["git", "-C", str(repo_root), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
            add_cmd = ["git", "-C", str(repo_root), "add", "-A", "--", "."]
            if exclude_patterns:
                add_cmd.extend(f":(glob,exclude){pat}" for pat in exclude_patterns)
            subprocess.run(add_cmd, env=env, check=True, capture_output=True, timeout=60)
            tree_sha = subprocess.check_output(
                ["git", "-C", str(repo_root), "write-tree"], env=env, text=True, encoding="utf-8", errors="replace", stderr=subprocess.PIPE, timeout=60
            ).strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        err = exc.stderr.decode("utf-8", errors="replace").strip() if isinstance(exc, subprocess.CalledProcessError) and isinstance(exc.stderr, bytes) else str(exc)
        raise RuntimeError(f"failed to hash git worktree ({err})") from exc
    return head_sha, tree_sha


def _parse_test_counts(output: str, returncode: int) -> tuple[int, int, bool]:
    clean = SUITE_HEADER_RE.sub("", ANSI_RE.sub("", output))
    tap_oks = TAP_OK_RE.findall(clean)
    tap_skips = sum(1 for tail in tap_oks if TAP_SKIP_DIRECTIVE_RE.search(tail))
    tap_passes = max(0, len(tap_oks) - tap_skips)
    skipped = (
        sum(int(n) for n in re.findall(r"^[ℹ#]\s*(?:skip|skipped|todo|cancelled)\s+(\d+)\b", clean, re.MULTILINE))
        + sum(int(n) for n in re.findall(r"\b(\d+)\s+(?:skipped|todo)\b", clean))
        + sum(int(n) for n in re.findall(r"\bskipped=(\d+)\b", clean))
        + tap_skips
    )
    if ZERO_TESTS_RE.search(clean):
        return 0, skipped, True
    unit_runs = [int(n) for n in re.findall(r"\bRan\s+(\d+)\s+tests?\b", clean)]
    py_passes = [int(n) for n in RUNNER_SUMMARY_PASS_RE.findall(clean)]
    node_passes = [int(n) for n in re.findall(r"^[ℹ#]\s*pass\s+(\d+)\b", clean, re.MULTILINE)]
    checked_m = re.findall(r'"checked_files"\s*:\s*(\d+)', clean)
    has_counts = bool(
        unit_runs
        or py_passes
        or node_passes
        or checked_m
        or tap_oks
        or TAP_PLAN_RE.search(clean)
        or re.search(r"^[ℹ#]\s*tests\s+\d+\b", clean, re.MULTILINE)
    )
    if not has_counts:
        ran = 1 if returncode == 0 else 0
        return ran, skipped, (ran == 0)
    unit_total = sum(unit_runs)
    other_passed = sum(py_passes) + sum(node_passes) + sum(int(n) for n in checked_m) + tap_passes
    ran = unit_total + other_passed
    unit_skips = sum(int(n) for n in re.findall(r"\bskipped=(\d+)\b", clean))
    effective_passed = max(0, unit_total - unit_skips) + other_passed
    return ran, skipped, (ran == 0 or effective_passed == 0)


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _cached_exit_code(doc: dict) -> int | None:
    if isinstance(doc.get("exit_code"), int) and not isinstance(doc.get("exit_code"), bool):
        return doc["exit_code"]
    checks = doc.get("checks")
    if isinstance(checks, list) and checks and all(isinstance(c, dict) for c in checks):
        return 0 if all(c.get("status") == "passed" and c.get("exit_code") == 0 for c in checks) else 2
    return None


def _export_external_receipt(repo_root: Path, git_dir: Path, common_dir: Path, encoded: str) -> str | None:
    ext_out = os.environ.get("STOP_RECEIPT_OUT", "").strip()
    if not ext_out:
        return None
    raw_out = Path(ext_out)
    target_raw = raw_out if raw_out.is_absolute() else (repo_root / raw_out)
    try:
        out_path = _check_nonsymlink(target_raw, "STOP_RECEIPT_OUT")
    except RuntimeError as exc:
        return f"Blocked: {exc}"
    if _is_within(out_path, repo_root) and not (_is_within(out_path, git_dir) or _is_within(out_path, common_dir)):
        return (
            f"Blocked: STOP_RECEIPT_OUT ({out_path}) is inside repo worktree ({repo_root}), "
            f"which mutates tree_sha after hashing; place it in git-dir ({git_dir}) or outside the worktree."
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(encoded, encoding="utf-8")
    return None


def _strict_json_loads(raw: str):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token: str):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)


def main() -> int:
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print("Usage: python stop_verify.py < stop_payload.json")
        return 0
    try:
        payload = _strict_json_loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except Exception as exc:
        print(f"Blocked: invalid Stop hook JSON stdin ({exc})", file=sys.stderr)
        return 2
    if not isinstance(payload, dict):
        return 2

    try:
        cwd = _check_nonsymlink(payload.get("cwd") or ".", "Stop hook cwd")
        repo_root, git_dir, common_dir = resolve_git_roots(cwd)
        _check_nonsymlink(repo_root, "Stop hook repo_root")
        ext_out_check = os.environ.get("STOP_RECEIPT_OUT", "").strip()
        if ext_out_check:
            raw_ext = Path(ext_out_check)
            _check_nonsymlink(raw_ext if raw_ext.is_absolute() else (repo_root / raw_ext), "STOP_RECEIPT_OUT")
        excludes = list(DEFAULT_EXCLUDES)
        q_env = os.environ.get("STOP_QUEUE_PATH", "").strip()
        if q_env:
            qp = _check_nonsymlink(Path(q_env) if Path(q_env).is_absolute() else (repo_root / q_env), "STOP_QUEUE_PATH")
            if _is_within(qp, repo_root) and not (_is_within(qp, git_dir) or _is_within(qp, common_dir)):
                excludes.append(qp.relative_to(repo_root).as_posix())
        head_sha, tree_sha = current_worktree_sha(repo_root, tuple(excludes))
        cp_digest, ignored_sensitive = compute_control_plane_state(repo_root, git_dir, common_dir)
    except RuntimeError as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        return 2

    allow_ignored_cp = os.environ.get("STOP_ALLOW_IGNORED_CONTROL_PLANE", "").strip() == "1"
    if ignored_sensitive and not allow_ignored_cp:
        print(
            f"Blocked: untracked gitignored control-plane/secret files unbound by tree_sha: {ignored_sensitive}",
            file=sys.stderr,
        )
        return 2

    verify_cmd = os.environ.get("STOP_VERIFY_CMD", "").strip()
    if verify_cmd:
        cmd_label = verify_cmd
    elif (repo_root / "scripts" / "check_repo.py").is_file():
        cmd_label = f"{sys.executable} scripts/check_repo.py"
    else:
        print("STOP_VERIFY_CMD is not set and scripts/check_repo.py was not found.", file=sys.stderr)
        return 2

    task_id = os.environ.get("STOP_TASK_ID", "").strip() or "stop-hook"
    gate_id = os.environ.get("STOP_GATE_ID", "").strip() or "stop-verify"
    spec_rev = os.environ.get("STOP_SPEC_REVISION", "").strip()
    env_fp = os.environ.get("STOP_ENV_FP", "").strip() or f"py{sys.version_info.major}.{sys.version_info.minor}-{sys.platform}"
    allow_skipped = os.environ.get("STOP_ALLOW_SKIPPED", "").strip() == "1"
    raw_steps = os.environ.get("STOP_STEPS_USED", "").strip()
    if raw_steps:
        try:
            steps_used = int(raw_steps)
        except ValueError:
            print(f"Blocked: invalid STOP_STEPS_USED={raw_steps!r} (must be non-negative integer)", file=sys.stderr)
            return 2
        if steps_used < 0:
            print(f"Blocked: STOP_STEPS_USED={steps_used} cannot be negative", file=sys.stderr)
            return 2
    else:
        steps_used = 1

    # 收据写入当前 worktree 专属 git-dir，零污染工作树且并行 worktree 天然隔离
    receipt_file = git_dir / "ai_stop_receipt.json"
    saved = {}
    if receipt_file.is_file():
        try:
            saved = _strict_json_loads(receipt_file.read_text(encoding="utf-8-sig"))
        except Exception:
            saved = {}

    saved_sha = saved.get("tree_sha") or saved.get("digest")
    saved_rc = _cached_exit_code(saved) if isinstance(saved, dict) else None
    saved_checks = saved.get("checks") if isinstance(saved, dict) and isinstance(saved.get("checks"), list) else []
    cache_meta_matches = (
        isinstance(saved, dict)
        and saved.get("head_sha") == head_sha
        and saved.get("control_plane_digest") == cp_digest
        and saved.get("steps_used") == steps_used
        and saved.get("task_id") == task_id
        and str(saved.get("spec_revision") or "") == spec_rev
        and str(saved.get("env_fingerprint") or "") == env_fp
        and len(saved_checks) == 1
        and isinstance(saved_checks[0], dict)
        and saved_checks[0].get("id") == gate_id
        and saved_checks[0].get("cmd") == cmd_label
    )
    saved_skip_cnt = saved_checks[0].get("tests_skipped") if cache_meta_matches else None
    skip_policy_ok = allow_skipped or (isinstance(saved_skip_cnt, int) and not isinstance(saved_skip_cnt, bool) and saved_skip_cnt == 0)
    if saved_sha == tree_sha and saved_rc == 0 and cache_meta_matches and skip_policy_ok:
        err = _export_external_receipt(repo_root, git_dir, common_dir, json.dumps(saved, ensure_ascii=False, indent=2))
        if err:
            print(err, file=sys.stderr)
            return 2
        return 0
    if payload.get("stop_hook_active") and saved_sha == tree_sha and saved_rc not in (None, 0) and cache_meta_matches:
        print(f"Stop loop guard: worktree ({tree_sha[:12]}) unchanged after prior failure; releasing stop.", file=sys.stderr)
        return 0

    raw_timeout = os.environ.get("STOP_TIMEOUT_SEC", "").strip()
    if raw_timeout:
        try:
            timeout_sec = int(raw_timeout)
        except ValueError:
            print(f"Blocked: invalid STOP_TIMEOUT_SEC={raw_timeout!r} (expected positive integer).", file=sys.stderr)
            return 2
        if timeout_sec <= 0:
            print(f"Blocked: invalid STOP_TIMEOUT_SEC={raw_timeout!r} (expected positive integer).", file=sys.stderr)
            return 2
    else:
        timeout_sec = 120
    clean_env = {**{k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}, "PYTHONDONTWRITEBYTECODE": "1"}
    anc_bins: list[str] = []
    cur_bin_dir = cwd
    while True:
        nb = cur_bin_dir / "node_modules" / ".bin"
        if nb.is_dir():
            anc_bins.append(str(nb))
        if cur_bin_dir == repo_root or cur_bin_dir.parent == cur_bin_dir:
            break
        cur_bin_dir = cur_bin_dir.parent
    if anc_bins:
        clean_env["PATH"] = os.pathsep.join([*anc_bins, clean_env.get("PATH", "")])
    popen_kwargs: dict[str, object] = {
        "cwd": cwd if verify_cmd else repo_root,
        "env": clean_env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True
    if verify_cmd:
        if os.name == "nt":
            popen_cmd: str | list[str] = f'cmd.exe /d /s /c "{verify_cmd}"'
            popen_kwargs["shell"] = False
        else:
            popen_cmd = verify_cmd
            popen_kwargs["shell"] = True
    else:
        popen_cmd = [sys.executable, "scripts/check_repo.py"]
        popen_kwargs["shell"] = False

    timed_out = False
    proc = subprocess.Popen(popen_cmd, **popen_kwargs)
    try:
        stdout_text, stderr_text = proc.communicate(timeout=timeout_sec)
        proc_rc = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=15,
            )
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            stdout_text, stderr_text = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            stdout_text, stderr_text = "", ""
        proc_rc = 2
    stdout_text = stdout_text or ""
    stderr_text = stderr_text or ""

    tests_ran, tests_skipped, zero_effective = _parse_test_counts(stdout_text + "\n" + stderr_text, proc_rc)
    try:
        post_head, post_tree = current_worktree_sha(repo_root, tuple(excludes))
        post_cp, post_ignored = compute_control_plane_state(repo_root, git_dir, common_dir)
    except RuntimeError as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        return 2
    dirty_verifier = (
        post_head != head_sha
        or post_tree != tree_sha
        or post_cp != cp_digest
        or bool(post_ignored and not allow_ignored_cp)
    )
    false_green = (not timed_out) and proc_rc == 0 and (zero_effective or (tests_skipped > 0 and not allow_skipped))
    effective_rc = 2 if (timed_out or false_green or dirty_verifier) else proc_rc
    chk_entry: dict[str, object] = {
        "id": gate_id,
        "cmd": cmd_label,
        "status": "passed" if effective_rc == 0 else "failed",
        "exit_code": effective_rc,
        "tests_ran": tests_ran,
        "tests_skipped": tests_skipped,
    }
    if timed_out:
        chk_entry["reason"] = "verifier_timeout"
    elif dirty_verifier:
        chk_entry["reason"] = "dirty_verifier_mutated_worktree_or_control_plane"
    receipt: dict[str, object] = {
        "task_id": task_id,
        "head_sha": post_head,
        "tree_sha": post_tree,
        "control_plane_digest": post_cp,
        "steps_used": steps_used,
        "env_fingerprint": env_fp,
        "human_takeover": False,
        "checks": [chk_entry],
    }
    if spec_rev:
        receipt["spec_revision"] = spec_rev
    encoded = json.dumps(receipt, ensure_ascii=False, indent=2)
    receipt_file.write_text(encoded, encoding="utf-8")
    err = _export_external_receipt(repo_root, git_dir, common_dir, encoded)
    if err:
        print(err, file=sys.stderr)
        return 2
    if effective_rc != 0:
        msg = (stdout_text[-1200:] + "\n" + stderr_text[-1200:]).strip()
        if timed_out:
            print(f"Verification timeout after {timeout_sec}s on worktree ({tree_sha[:12]}); process tree terminated.", file=sys.stderr)
        elif dirty_verifier:
            print(f"Verification blocked: STOP_VERIFY_CMD mutated worktree or control plane ({tree_sha[:12]} -> {post_tree[:12]}).", file=sys.stderr)
        elif false_green:
            print(f"Verification blocked (false-green guard on {tree_sha[:12]}: tests_ran={tests_ran}, tests_skipped={tests_skipped}):\n{msg}", file=sys.stderr)
        else:
            print(f"Verification failed on current worktree ({tree_sha[:12]}):\n{msg}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- **使用要点与适用边界**：
  - **路径守卫（`guard_paths.py`）**：统一按 `git rev-parse --show-toplevel` 锚定仓根，默认锁定 `.git`、`.github/workflows/*` 及全套 AI 控制面配置：`.hooks/*`、`.claude/*`、`.codex/*`、`.agents/skills/*`、`.mcp.json`、`.vscode/mcp.json`、`AGENTS*.md`、`CLAUDE.md`；人工治理维护时显式设 `GUARD_ALLOW_CONTROL_PLANE=1`。该脚本只拦截工具参数层的路径写入，不能替代 OS 沙箱防御任意 Shell 重定向或子进程写盘。
  - **完成门禁（`Stop Hook`）与下游收据直连**：收据默认写入当前 worktree 专属 `git-dir`，跨多套件累加 `pytest`/`unittest`/`node --test` 通过与 `skipped/todo/cancelled` 计数；通过 `STOP_RECEIPT_OUT`（及可选 `STOP_QUEUE_PATH`）导出的 JSON 严格遵循 `TreeBoundVerificationReceipt` Schema，可直接交给 [21 §2 收据校验](21-agent-patterns.md#接收外部回执保留未运行项)、[09 §3.3 评审风险分流](09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手) 与 `python3 scripts/validate_task.py --tree-receipt` 核验。仓库内若有超大未跟踪二进制产物，应先列入 `.gitignore` 以免拖慢临时索引哈希。
- **依据**：[守卫与 Stop](research/2026-12-12-hooks-guard-and-stop-trial.md)、[并行 Worktree](research/2026-12-12-hooks-multi-agent-worktree-trial.md)、[收据串联](research/2026-12-12-stop-hook-receipt-review-handoff-trial.md)、[Node 跳测防伪](research/2026-12-13-stop-hook-node-test-and-skip-false-green-oss-trial.md)、[子目录绕过](research/2026-12-13-guard-paths-subdir-cwd-and-git-hooks-bypass-oss-trial.md)与[控制面联接点及脏验证器阻断五仓实测](research/2026-12-19-control-plane-link-parity-plan-contract-hook-containment-and-eval-bridge-oss-trial.md)；
  - **依据（跨模块与多端）**：[四模块交接](research/2026-12-13-cross-module-worktree-stop-receipt-triage-oss-trial.md)、[控制面防自改](research/2026-12-13-control-plane-guard-review-parity-oss-trial.md)、[Codex Hooks](research/2026-12-17-codex-hooks-trust-worktree-and-control-plane-parity-trial.md)、[三仓实测](research/2026-12-17-stop-receipt-review-and-ab-eval-oss-trial.md)、[内联脚本五仓](research/2026-12-18-inline-guide-monorepo-control-plane-tree-receipt-and-sfc-oss-trial.md)、[波次交接五仓](research/2026-12-18-monorepo-wave-handover-sliding-precheck-and-review-oss-trial.md)、[嵌套控制面五仓](research/2026-12-18-monorepo-nested-governance-stop-handover-and-triage-oss-trial.md)、[忽略控制面防篡改五仓](research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)及[Stop 步数与收据核验五仓](research/2026-12-19-stop-steps-receipt-verifiers-loop-preflight-and-posix-ancestors-oss-trial.md)；核实 2026-12-17。

### 同名事件不等于可直接迁移（Claude Code → Codex）

**Codex 发布标签 `rust-v0.162.1` 的迁移边界：** 本仓模板明确位于 `.claude/`，并非 Codex 适配器；迁移时先改配置发现路径、复核定义信任，再核对输入和输出，不能只换目录或 matcher。

- **匹配了也可能没有检查到文件**：Codex 的 `Edit` / `Write` 是 `apply_patch` 别名；事件仍传 `tool_name: "apply_patch"` 和 `tool_input.command` 补丁文本。本仓脚本只取 `file_path` / `notebook_path`，此输入会正常退出但不返回决定；不要据“Hook 运行成功”宣称迁移成功
- **`ask` 不能照搬**：Claude 的 `PreToolUse` 可请求询问；该 Codex 版本会把 `permissionDecision: "ask"` 记为失败，并继续工具调用。需要人的确认应使用目标宿主支持的审批入口，不以这个返回值代替审批
- **异步只作反馈**：两者的后台 Hook 都不能阻止触发它的动作；Claude 当前文档还说明普通 `async` 启动后不再执行 Hook 的 `timeout`，Codex 则仍执行超时。迁移长测试或日志时也要重验结束／取消条件，不能只复制 `async: true`
- **`.codex/hooks.json` 格式、信任与 Worktree 三条硬边界**（详见[五模块实测](research/2026-12-17-codex-hooks-trust-worktree-and-control-plane-parity-trial.md)）：
  - **格式与命令**：不可带 UTF-8 BOM 或混入 `"type": "http"`，否则整份解析失败清空守卫且 `--strict-config` 不查 `hooks.json`；仅认 `PreToolUse`、`PostToolUse`、`Stop`、`SessionStart` 等 14 个 PascalCase 事件名，命令用仓库相对路径（如 `python3 .hooks/guard_paths.py`），勿照搬 `"if"`、`"onFailure"` 或 `${CLAUDE_PROJECT_DIR}`。
  - **批准与绕过兜底**：`--trust` 仅解锁发现，仍需本机 `/hooks` 批准写入 `$CODEX_HOME`；无头新 `CODEX_HOME`、[Cloud #66862](https://github.com/openai/codex/issues/66862) 与 [Work #64534](https://github.com/openai/codex/issues/64534) 均不自动运行。`git worktree` 回退读主检出（[#27133](https://github.com/openai/codex/issues/27133)），`apply_patch`（[#27833](https://github.com/openai/codex/issues/27833)）与 Code Mode `exec`（[#23411](https://github.com/openai/codex/issues/23411)）仍有绕过单，须配合 [17](17-troubleshooting.md) 与 [18](18-team-adoption.md) 离线门禁。

以上对照的证据与边界见[跨宿主迁移核对](research/2026-10-12-development-conditions.md#hook-跨宿主迁移匹配成功不等于协议适配)。

**依据**：Codex 官方契约、固定发布源码 `rust-v0.162.1` 与本仓合成 stdin 对照（2026-10-15 核实）。

## 3. 权限模式

需要逐项审查时用 Manual / default；日常修改可用 acceptEdits，只有隔离容器或虚拟机等环境才考虑 bypassPermissions。

| 模式 | 说明 | 适用 |
|---|---|---|
| Manual / default | 通常询问写入、命令等；内建只读操作及有效 allow 规则可免询问 | 需要逐项审查时 |
| acceptEdits | 工作目录／附加目录内编辑及常见文件操作命令可自动通过 | 审阅中的日常修改 |
| plan | 规划工作流，不是 OS 只读隔离；命令行为取决于 auto 可用性和设置 | 先探索，再批准实施 |
| **auto** | 规则及免审批路径先处理，其余适用动作交分类器；并非每个动作都经模型审核 | 接受分类器误差、且有隔离兜底的任务 |
| dontAsk | 拒绝原本需要询问的调用；免审批／预批准动作仍可执行 | 预先收紧规则的 CI／脚本 |
| bypassPermissions | 跳过多数审批，仍有例外 | **仅隔离容器／虚拟机等环境** |

**Plan 的放行取决于入口，不是 OS 隔离。** 交互终端已提供 bypass 切换时，Plan 本身不再拦编辑或审核 shell；`-p`、SDK 和 VS Code 聊天面板不适用此例外。其余入口中，auto 可用且 `useAutoModeDuringPlan` 开启（默认）时由分类器审核 shell；否则，内置只读集合以外的命令需要批准。显式权限规则和关键路径删除仍另行处理。

- **auto 的入口边界与非交互严格退出（`v2.1.337`）**：内建 auto 默认针对交互终端与 VS Code；自 **Claude Code `v2.1.337`（2026-12-04）** 起，`claude -p` 与 Agent SDK 在 `auto` 模式下若某动作无法完成安全分类审查，会直接以 `is_error: true` 退出码 `1` 中止。确属受控隔离环境且需保留旧放行行为时，才显式设 `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR=1`。
- **MCP Hook 来源识别（`v2.1.337`）**：MCP 工具触发的 Hook 载荷现包含布尔字段 `built_in`，策略脚本可直接区分客户端内置 MCP 与用户／项目接入的外部 MCP 服务。
- **规则求值**：权限规则可在 `.claude/settings.json` 等设置层配置，按 deny → ask → allow 求值；`Agent(model:opus)` 这类参数规则用于 deny／ask，不是任意参数 allow。具体设置先查官方当前文档。
- **⚠️ v2.1.246 提醒**：`Bash(git * main)` 这类**通配符写在子命令前面**的 allow 规则，会把插在子命令前的选项也匹配进去，存在被绕过的风险。

**依据**： [权限规则](https://code.claude.com/docs/en/permissions#permission-modes)、[模式说明](https://code.claude.com/docs/en/permission-modes)（Plan 段 2026-11-22 重核官方文档）、[按输入参数匹配](https://code.claude.com/docs/en/permissions#match-by-input-parameter)；核实 2026-10-15（UTC+8）。

## 4. Auto mode：实测数据

先限制凭证、写入和出网范围，再决定把哪些审批交给分类器或 Hook。以下数据来自 Anthropic《Claude Code auto mode》（2026-03-25）公布的历史评估；不是本仓实测，也不是当前所有版本的安全率。

**架构**
- 输入层：一个提示注入探测器先检查工具输出；
- 输出层：历史设计剥离 Agent 解释和工具输出，减少直接操纵分类器的入口；**不保证抵抗所有注入**，被劫持的主 Agent 仍可能发出漏过检查的动作。当前客户端请求还包含 CLAUDE.md，并可接收 Hook 的 `classifierContext`（v2.1.236+），不能把历史简图当成完整现行输入契约；
- 分两级：先用快速的单 token 判断，只有可疑时才启用思维链推理。

**默认拦截约 20 条规则**：不可逆的破坏（强推、大量删除）、降低安全性（关日志、装持久化后门）、越过信任边界（运行不可信代码、扫描凭证）、绕过共享基础设施（直接部署生产）。

| 数据集 | 第一级误拦率 | 最终误拦率 | 漏放率 |
|---|---|---|---|
| 真实流量（1 万个动作） | 8.5% | **0.4%** | — |
| 真实的“过度执行”动作（52 个） | — | — | **17%** |
| 合成的数据外泄（1000 个） | — | — | 5.7% |

- 被拦后可尝试安全替代路径；可交互时，连续 3 次或累计 20 次分类器拒绝会回退询问；无提示宿主的 `-p` 不会因此转交人工（`v2.1.337+` 遇无法完成安全审查的动作默认直接退出 `1`）。计数与回退见官方说明。
- **`v2.1.340`（2026-12-08）两项新增硬拦截**：① **浏览器与模拟器 MCP 强制安全门**——`auto` 模式下，当安全分类器标记来自 MCP 服务器的浏览器／模拟器动作（例如 Playwright 点击高危页面元素）时，**即使本地权限规则写了 `allow` 也会被强制拦截**；② **`acceptEdits` 模式下的 `mv` 询问**——`acceptEdits` 现对每次 `mv` 默认弹窗确认，无头、后台与定时任务若依赖 `mv` 重命名文件，须显式配置 `Bash(mv *)` 等放行规则。
- **定位**：用来替代 `--dangerously-skip-permissions`，**不适合高风险基础设施**，也不能代替环境隔离。17% 的漏放率意味着它只是一层防护，不是全部。

**第三方实测：auto mode 可以被绕过**
- Embrace The Red（2026-08-31）构造了一条攻击链：让 Claude 在“总结网页”时从 WebFetch 改用 curl，下载一个 ZIP，Claude 拒绝执行里面的二进制文件，却**自己写了 Python 解码脚本，并在攻击者解压的目录里运行**，结果被同名的 `struct.py` 劫持。
- 作者迭代载荷后的三个变体各测 5 次，分别为 3/5、3/5、4/5；只支持该攻击链可行，不能与不同条件的受托测评直接比较。原始来源和边界见 [10 安全](10-security.md#2-2026-年的真实事件与研究)。

**人工审批也可能漏检**：一个限时模拟审批游戏的 4 万局数据中，玩家平均漏掉约 1/3 的威胁，藏在 `npm run` 后面的恶意脚本漏掉一半以上；题目威胁占比和参与方式与生产不同，**不能外推为实际团队漏检率，也不能据此比较人与 auto mode 谁更安全**（[原文与局限](10-security.md#2-2026-年的真实事件与研究)）。这支持保留环境防线：无论采用哪种审批，仍限制凭证、写入和出网范围。防范上，不让 Agent 在下载来的目录里执行代码（Python 会优先导入当前目录里的同名模块）；处理不可信内容的会话不给执行权限。

本节的现行契约与第三方采用取舍详见[核查记录](research/2026-10-12-development-conditions.md#权限模式与第三方-hook按实际审批方向选择)。

**Codex 的对应机制：Auto-review**：reviewer 选择与 CLI `--approve-for-me` 的完整组合配置不同；不自动扩大长期配置，不表示单次获批提权不能越过原沙箱。审批策略不等于交互界面，Computer Use App 级审批仍直接交给用户。当前默认策略在 `codex-rs/prompts/templates/guardian/policy.md`；本地 `policy`、`extra_policy` 与托管优先级须分别核对，统一详见 [Codex 专题](01-agents/codex.md#审批沙箱与-auto-review)。

**依据**： Anthropic《Claude Code auto mode》（2026-03-25；2026-10-15 重读原文）、[auto mode 回退说明](https://code.claude.com/docs/en/permission-modes#when-auto-mode-falls-back)、Codex Auto-review 官方文档与固定源码（2026-10-11 补核）； Embrace The Red 攻击链（2026-08-31）； 限时审批模拟游戏（4 万局，非生产）； 采用判断；核实 2026-10-15（UTC+8）。

<a id="auto-review-unavailable"></a>
### 升级后 auto 无法审查：先恢复审批通路

**出现 `no safety verdict` 或“auto 不可用”时，先核审查通路；需要继续有人值守的工作，可切 Manual 并核有效审批规则，不先换模型、加 effort 或关闭权限检查。** 先记下 `claude --version`、当前权限模式、provider／网关入口和相关设置，再区分“没有审查结论”与“分类器给出了拒绝理由”。前者不代表动作安全，后者也不应靠换入口重试绕过。

**2.1.319 有一项会改变升级选择的行为：关闭 telemetry 或 feature flags 的 auto 会话（包括部分网关路径），服务器不能检查的调用改为询问或拒绝，不再自动回退内建分类器。** 官方明确 Bedrock、Vertex、Foundry 不受这项变化影响。当前权限文档仍概括“服务器不审查会话时回退分类器”，这里按固定版本发布说明收窄，不能由一个网关故障推断所有 provider 都失效。

| 你要继续做什么 | 选择与验收 |
|---|---|
| 继续有人值守的开发 | 2.1.319／2.1.321 的 CLI 帮助列出 `claude --permission-mode manual`，权限配置中的对应值仍是 `default`。先核有效 allow／ask：离开 auto 会恢复此前被它移除的宽 allow 规则，`Bash(*)` 等可能仍免询问；不能只凭 Manual 模式名保证逐项审批。保留原有沙箱及组织策略，已有且适合任务的 `acceptEdits` 配置无需为了排障改宽 |
| 保留服务器端 auto 审查 | 先确认上游实际支持审核协议，再核网关是否保留相应 beta 标识、请求的 `safeguards`、响应／流事件的 `safeguard_results` 及工具调用 ID；仅透传字段不能补出上游没有的审查能力 |
| 服务器审查确实不可用，仍希望用 auto | 🧪 在组织允许、分类器模型可调用且数据发送与费用已获授权时，可在启动新会话前评估临时设置 `CLAUDE_CODE_AUTO_MODE_SERVER=0`。这是改用 Claude Code 发出的分类器请求，会另有 token 用量；不是离线检查，也不保证分类器与主模型相同 |
| 继续无人值守的 `-p`／CI | 没有可用审批宿主时，让需批准的动作停下并报告；`--permission-prompts none` 会拒绝它们，不会自动批准。不要把交互式 Manual 当无人值守替代方案 |

**成功要看原动作与产物，并区分“工作继续了”和“auto 审查恢复了”。** Manual 下完成 Bash／Write 只证明该工作路径可用；要接收 auto 恢复，另核本次需分类器检查的目标动作确有对应审查结果。2.1.319 修复了 `/status` 在服务器审查未到达会话时仍显示 Enabled 的问题；同版还将 `-p` 因没有可用安全检查而拒绝动作时，text／JSON 输出的退出码从 0 修正为 1。CI 应一起核返回码、错误内容、预期改动和项目检查；这项修复不覆盖所有拒绝或所有输出格式。两版原生帮助还提示：print／非 TTY 下，验证失败的 settings 文件会被静默忽略，因此“没有配置报错”不证明设置生效。

社区中有 z.ai 用户自报 2.1.321 设置 `SERVER=0` 后恢复，但回复仅有机器人收件确认；官方也明确不支持经网关路由到非 Claude 模型。该个例可提示排查方向，不能作为 GLM 兼容性或审查质量保证。对真正的分类器拒绝、缺失权限或组织策略限制，保留原边界并交给有权批准的人处理。

**依据**：[2.1.319 changelog](https://github.com/anthropics/claude-code/blob/0ed94698aa0aeee471465fc9c867c2e8434c4d68/CHANGELOG.md#L3-L40)、[无审查结论诊断](https://code.claude.com/docs/en/errors#the-server-returned-no-safety-verdict)、[分类器计费](https://code.claude.com/docs/en/auto-mode-classifier-billing.md)、[权限模式](https://code.claude.com/docs/en/permission-modes#server-side-classifier-review)、[网关范围](https://code.claude.com/docs/en/llm-gateway)；[z.ai #1453](https://github.com/zai-org/feedback/issues/1453)；Linux 2.1.319／2.1.321（2026-11-11）与 Windows `2.1.281` 实测：2026-12-13，`autoMode` 数组按段整替，先 `defaults` 导出再追加、回退用 `reset --yes`，见[记录](research/2026-12-13-claude-automode-and-doctor-runtime-trial.md)。

## 5. 沙箱

| 层级 | 做法 | 适用 |
|---|---|---|
| Shell 沙箱 | Claude Code：macOS Seatbelt / Linux、WSL2 bubblewrap；只覆盖沙箱内命令，原生 Windows 不支持 | 本机命令；有效设置见下文 |
| OS 级沙箱（Copilot） | GitHub Copilot 本地沙箱 2026-10-07 正式可用：基于微软 MXC，在三大系统上限制文件、网络、Git 和 GitHub CLI 凭证；**企业托管设置可以强制开启且开发者无法放宽** | 用 Copilot 的团队 |
| 容器 | devcontainer、container-use（每个 Agent 一个容器）、aicontainer | 放开权限的自动任务 |
| 微虚拟机 / 虚拟机 | brood-box、Lima、Incus | 不可信代码、高风险任务 |
| 云端临时环境 | Claude Code on the web、Codex Cloud | 无需本地环境的任务 |

**先核覆盖，再选隔离层**：官方文档明确文件工具、Hook 和 MCP 进程在 shell 沙箱外；缺必需依赖时默认还可无沙箱继续。要同时约束这些进程，需在容器／虚拟机等外层边界运行整个 Agent；要保护 shell 路径，先按 [10 的有效配置](10-security.md#32-claude-code-沙箱操作手册)核退出／排除项、凭证和出网范围，不能只打开 `/sandbox` 就宣布受保护。

Anthropic《How we contain Claude》（2026-05）的结论：
1. **环境边界胜过行为约束**：一次诱导外泄 AWS 凭证的攻击，最后只有出网拦截挡住了；
2. 按用户专业程度选择隔离方式（开发者能看懂 bash 命令，普通知识工作者看不懂）；
3. **成熟工具胜过自研组件**：虚拟机管理程序和系统调用过滤很可靠，Anthropic 自研的代理反而出过漏洞；
4. 历史漏洞：项目配置里的 hook 曾在信任提示出现**之前**执行，官方称已修复；不能据此推断当前入口行为，非交互脚本仍须按 [10 的配置来源边界](10-security.md#3-防护原则)处理。另有通过“已批准的域名”外泄数据的事件（上传到攻击者在合法服务上的账号）。

**依据**： [Claude Code 沙箱文档](https://code.claude.com/docs/en/sandboxing#what-runs-outside-the-sandbox)、[GitHub Copilot 本地沙箱公告](https://github.blog/changelog/2026-10-07-local-sandboxing-for-github-copilot-now-generally-available/)（2026-10-07）、[container-use](https://github.com/dagger/container-use)、[aicontainer](https://github.com/stefanoginella/aicontainer)、[brood-box](https://github.com/stacklok/brood-box)、Anthropic《How we contain Claude》（2026-05）； 选择判断；核实 2026-10-15（UTC+8）。

## 6. 机械预算与零进展死循环熔断

命令权限与沙箱只解决「能不能做」，长程无人值守任务还必须由护栏机械解决「何时必须停下」；OWASP Top 10 for LLM Applications 2026 将其归类为 **LLM06:2026 Unbounded Consumption**。

1. **告警与静态步数顶 ≠ 熔断器**：账单邮件无法阻止跨夜空转，`--max-turns` / `--max-budget-usd` 既不识别同错死循环，也会被外层守护重启绕过且存在事后扣费超支（详见 [02 预算熔断](02-models-and-cost.md#编码-agent-失控循环tokenmaxxing与三层机械预算熔断)）。
2. **三层机械熔断护栏（经 16 条公开 SWE-bench Verified 轨迹校准）**：
   - **Layer 1（单会话硬顶 + 85% 预警）**：限制总费用与 token，对 `input_tokens > 272K` 发阶梯加价提醒，并在 85% 预算处触发 `L1_PREFLIGHT_HEADROOM_WARN` 对冲单次大调用超支；
   - **Layer 2（单 Agent 日配额）**：按 `(agent_id, day)` 累计跨重启开销，封堵重启重置漏洞；
   - **Layer 3（探索感知 + 提醒后断路）**：相同 `(tool_name, action_hash, obs_hash)` 连续 `>= 4` 次（`L3_ACTION_OBS_LOOP`）、同错第 3 次提醒且第 **4** 次断路（`L3_REPEAT_ERROR_LOOP`）、重试放大（单步 `>= 5` / 连续 `>= 8`），并豁免新颖只读探索（避免误杀 14–31 步正常只读排障）。
3. **优雅检查点与离线门禁**：断路须落盘 `preserved_last_good_step` 与在途撤销标记 `in_flight_revocation_required`；可用 [`check_agent_budget_circuit_breaker.py`](../experiments/agent-budget-circuit-breaker/README.md) 直接核验 Claude Code `stream-json`／会话日志、Codex `exec --json`、OTel、`.traj.json` 或 [22 · A/B 导出臂](22-agent-evaluation.md)，空轨迹、越界软链与 `cost_usd: null` 均闭锁报错，见[多客户端轨迹实测](research/2026-12-18-multi-client-budget-routing-and-monorepo-rules-mcp-oss-trial.md)。**未验证**：云端网关实时拦截、生产级在途撤销协议与并发共享预算（独立盲评**「未评」**）。

## 来源

- [编码 Agent 失控循环与三层机械预算熔断审计](research/2026-12-12-agent-budget-circuit-breaker-audit.md)、[16 条真实公开轨迹重放校准](research/2026-12-12-budget-breaker-real-trace-replay.md)、[OpenHands `stuck_detector.py`](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/stuck_detector.py)、[OpenHands `#6104`](https://github.com/OpenHands/software-agent-sdk/issues/6104)、[Claude Code `#100111`](https://github.com/anthropics/claude-code/issues/100111)
- [Zylos Research（2026-05-02）](https://zylos.ai/research/2026-05-02-ai-agent-cost-engineering-token-economics/)、[OCP Agentic AI 白皮书（2026-10）](https://www.opencompute.org/wp-content/uploads/2026/10/AI-Fabric-for-Agentic-AI-Whitepaper-2026-v1.0-Final.pdf)、[Apart Research Incident Response Sprint（2026-09-11）](https://apartresearch.com/sprints/ai-incident-response-sprint-2026-09-11-to-2026-09-13)
- [Ramp OCA 取舍与P55统一证据](research/2026-10-13-context-tool-choice.md#p55能力接入纠偏与授权边界)
- [Hooks 参考](https://code.claude.com/docs/en/hooks)、[Hooks 指南](https://code.claude.com/docs/en/hooks-guide)
- [Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode)、[How we contain Claude](https://www.anthropic.com/engineering/how-we-contain-claude)、[Claude Code sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)
- [anthropics/claude-code examples/settings](https://github.com/anthropics/claude-code/tree/main/examples/settings)（lax / strict / bash-sandbox 三套示例）
