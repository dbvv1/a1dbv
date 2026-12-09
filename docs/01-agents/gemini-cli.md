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
"""Fail-closed BeforeTool hook for Gemini CLI v0.73.0+."""
import json, re, shlex, sys

LOCKED_PREFIXES = (".gemini/", ".git/", "tests/locked/")
DANGEROUS_BINS = {"rm", "mkfs", "dd", "shutdown"}


def strip_env_assignments(tokens: list[str]) -> list[str]:
  idx = 0
  while idx < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=.*", tokens[idx]):
    idx += 1
  return tokens[idx:]


def main() -> int:
  try:
    event = json.load(sys.stdin)
    tool = str(event.get("tool_name", ""))
    args = event.get("tool_input") or {}
    path = str(args.get("file_path") or args.get("path") or "")
    if any(path.lstrip("./").startswith(p) for p in LOCKED_PREFIXES):
      json.dump({"decision": "deny", "reason": f"Locked path blocked: {path}"}, sys.stdout)
      return 0
    cmd = str(args.get("command", ""))
    if cmd and "shell" in tool:
      core = strip_env_assignments(shlex.split(cmd))
      if core and core[0].rsplit("/", 1)[-1] in DANGEROUS_BINS and "-rf" in core:
        json.dump({"decision": "deny", "reason": f"Destructive command blocked: {cmd}"}, sys.stdout)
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

**依据**：[Gemini CLI Hooks 文档](https://geminicli.com/docs/hooks/)、[Hooks Reference](https://github.com/google-gemini/gemini-cli/blob/main/docs/hooks/reference.md)、[MCP Server 配置规范](https://geminicli.com/docs/tools/mcp-server/)、[Extension Reference](https://geminicli.com/docs/extensions/reference/)；核实 2026-12-08。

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

set +e
GEMINI_CLI_TRUST_WORKSPACE=true gemini -s \
  -m gemini-4-neon \
  --output-format json \
  -p "修复失败的单元测试并运行 pytest -q，仅做最小代码变更" >"$OUT_JSON"
rc=$?
set -e

case "$rc" in
  0)
    jq -e '.error == null and (.response | length > 0)' "$OUT_JSON" >/dev/null
    jq '{tokens: .stats, summary: (.response | .[0:200])}' "$OUT_JSON"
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
