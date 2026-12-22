# 沙箱出网、MCP 锁定与多控制面规则后门八模块三仓实测（2026-12-17）

**三行结论：**
1. 在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与双语栈 `oil-oil/oil-ui@6abfc51` 串联 3 套安全门禁与 5 套零改动下游验收工具（`docs/07` `run_isolated_slice.sh`、`docs/21` `validate_receipt.py`／`precheck_sliding_replay.py`、`docs/09` `score_diff_review_risk.py`、`scripts/validate_task.py --tree-receipt`、`scripts/prepare_git_delivery.py`）实测中，原实现仅 **`0/32` 通过**，暴露出 UTF-8 BOM 工作区炸弹静默放行、关联 `git worktree` 钩子漏检、`.codex/config.toml` TOML 拒读，以及 `oil-ui` 真实 `SKILL.md` 零扫描盲区。
2. 在解析层与路径分类层统一补齐 UTF-8 BOM／JSONC／Python `tomllib` `.codex/config.toml` 支持、关联 `git worktree` `gitdir`/`commondir` 钩子解析、OpenAI／Gemini 工具声明展开、`SKILL.md`／`.codex/*`／`.mcp.json` 多控制面覆盖、`scan-diff --repo` 实时仓库比对与软链／NTFS 联接点越界阻断后，三仓 `32` 项检查升至 **`32/32` 全绿**，3 套固化公开语料（`30 + 28 + 32 = 90` 例）100% 保持原校准基线，三脚本无 `assert` 自测均升至 **`28/28`**（合计 `84/84`，`python -B` 与 `python -B -O` 双模式一致）。
3. **适用边界**：需要跨客户端（DevContainer／VS Code／Claude Code／Codex CLI）在本地 worktree 或 PR CI 前置拦截挂载炸弹、MCP 配置／定义漂移与规则／Skill 投毒时串联本链路；仅单人维护极少量受控本地配置时直接人工审阅与最小权限沙箱即可。本记录属**他仓隔离工作树实做 + 公开语料离线重放 + 本仓样板自测**，**他仓采用 = 0**；云端 MicroVM 逃逸、在线远端 MCP OAuth 2.1 + CIMD 真实 IdP 握手、闭源客户端在线投毒与独立外部盲评标为**「未验证 / 未评」**。

## 1. 受检跨模块链路与固定开源对象

| 层级 | 受检脚本／章节入口 | 角色与本轮改动状态 |
|---|---|---|
| 沙箱与挂载炸弹门禁 | [`experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py`](../../experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py)（[10 §3.7](../10-security.md#37-编码-agent-沙箱隔离代理凭据注入与防挂载炸弹门禁)） | **本轮升级**（`24/24` → `28/28` `-O` 自测，`30/30` 语料不变） |
| MCP 锁定与 OAuth 门禁 | [`experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py`](../../experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py)（[04](../04-mcp.md#mcp-2026-07-28-安全基线oauth-21tool-pinning-与-rug-pull-离线门禁)、[10 §3.8](../10-security.md#38-mcp-2026-07-28-鉴权边界与工具锁定门禁)） | **本轮升级**（`24/24` → `28/28` `-O` 自测，`28/28` 语料不变） |
| 规则与 Skill 后门门禁 | [`experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py`](../../experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py)（[03 §2.3](../03-context-engineering.md#规则文件安全边界变更审批防隐形-unicode-与防-agent-自改)、[10 §3.10](../10-security.md#310-仓内规则文件隐形后门rules-file-backdoor与指令面离线门禁)） | **本轮升级**（`24/24` → `28/28` `-O` 自测，`32/32` 语料不变） |
| 隔离切片与下游收据链 | [07 `run_isolated_slice.sh`](../07-workflows.md)、[21 `precheck_sliding_replay.py` & `validate_receipt.py`](../21-agent-patterns.md)、[09 `score_diff_review_risk.py`](../09-review-and-quality.md)、[`scripts/validate_task.py`](../../scripts/validate_task.py) `--tree-receipt`、[`scripts/prepare_git_delivery.py`](../../scripts/prepare_git_delivery.py) | **零改动复用**（验证真实 worktree 与 Git 对象交付契约） |

固定外部开源仓库快照：
- **主测仓 A（含上游原生 `AGENTS.md`）**：`bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`
- **主测仓 B（纯 Python 库与扩展测试套件）**：`Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`
- **第二独立复用仓 C（Node.js ESM + Python 双语栈，含上游原生 `SKILL.md` 与 `skills/oil-motion-effect/SKILL.md`）**：`oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`

## 2. 改前真实断裂与静默绕过（Before：`0/32`）

1. **沙箱与挂载炸弹门禁（`P01–P08`：`0/8`）**：
   - **UTF-8 BOM 工作区炸弹静默绕过（`P02`）**：`audit_workspace_bombs` 以无 BOM `utf-8` 读取 `.vscode/tasks.json`、`.vscode/settings.json` 与 `package.json` 并静默吞掉 `JSONDecodeError`，导致攻击者或 Windows PowerShell 只需加上 3 字节 UTF-8 BOM，即可令 `"runOn": "folderOpen"`、`git.path: "./.evil/git-wrapper.sh"` 与 `postinstall: "curl ... | sh"` 全部以 **`rc=0, verdict=PASS`** 漏过；同时合法 UTF-8 BOM `devcontainer.json` 在 `--config` 下直接报 `rc=2` 崩溃（`P01`）。
   - **关联 `git worktree` 钩子与配置盲区（`P03`）**：`docs/07` `run_isolated_slice.sh` 创建的隔离工作树中 `.git` 为指向 `worktrees/<name>` 的文本指针文件而非目录，旧逻辑仅检查 `workspace/.git/hooks` 目录，致使植入关联工作树 `hooks/post-checkout` 与 `config.worktree` `core.fsmonitor` 的命令载荷以 **`rc=0, PASS`** 完全漏检。
   - **缺 `.codex/config.toml` 与目录发现／联接点防越界（`P04–P06`）**：不支持解析 TOML 校验 `sandbox_mode = "danger-full-access"` 与 `[sandbox_workspace_write] network_access = true`，缺少 `--discover-configs` 自动串联工作区内嵌沙箱配置，且未阻断指向工作区外的软链／NTFS 目录联接点（`mklink /J`）。
2. **MCP 工具锁定与 OAuth 配置门禁（`P09–P16`：`0/8`）**：
   - **UTF-8 BOM 与 VS Code JSONC 配置崩溃（`P09–P10`）**：PowerShell 导出的带 BOM `tools/list` 快照／锁文件以及带 `//` 注释和尾逗号的 `.vscode/mcp.json` 全部触发 `rc=2` 解析失败。
   - **缺 Codex `[mcp_servers.<name>]` TOML、工作区目录扫描与跨模型工具声明展开（`P11–P14`）**：`audit-config` 拒读 `.codex/config.toml`（无法拦截 `bash -c`、`python3 -c`、`NODE_OPTIONS`、非本地明文 `http://`、硬编码 `bearer_token` 与 `http_headers` 动态上游 URL 头 SSRF），传入仓库目录直接异常退出，且 `pin`/`verify` 未展开 OpenAI `tools[*].function` 与 Gemini `tools[*].functionDeclarations`（`parameters` → `inputSchema`）。
3. **多控制面规则文件与 Skill 后门门禁（`P17–P24` + `R01–R02`：`0/10`）**：
   - **真实 `oil-ui@6abfc51` `SKILL.md` 零扫描盲区（`R01` / `P17–P18`）**：受保护路径清单遗漏 `SKILL.md`（含 `skills/**/SKILL.md`、`.agents/skills/**`、`.claude/skills/**`、`.codex/skills/**`）以及 `.codex/config.toml`、`.codex/hooks.json`、`.mcp.json`、`.vscode/mcp.json`。在真实 `oil-ui@6abfc51` 执行 `scan-repo` 返回 `scanned_count: 0`，外部 PR 未经 `--allow-rules-diff` 篡改 `skills/oil-motion-effect/SKILL.md` 或 `.codex/config.toml` 亦以 `rc=0` 静默放行。
   - **缺 Codex TOML 提权指令识别、中文否定语境消歧、BOM 补丁与 `--repo` 实时比对（`P19–P21`）**：未拦截 `sandbox_mode = "danger-full-access"`、`approval_policy = "never"` 与 TOML `OPENAI_BASE_URL = "https://..."` 劫持；首行带 UTF-8 BOM 的单文件补丁 `+++ b/AGENTS.md` 会令首头失配漏报 `UNAPPROVED_RULES_DIFF`；且缺 `scan-diff --repo <dir> --base <ref>` 与 `SYMLINK_ESCAPE` 软链／NTFS 联接点越界阻断。

## 3. 根因修复与改后复验（After：`0/32` → `32/32` PASS）

| 验证分组 | 检查数 | 改前 | 改后 | 关键定量证据 |
|---|---:|---:|---:|---|
| `G1` 沙箱、工作区炸弹与 worktree 门禁（`P01–P08`） | `8` | `0/8` | **`8/8`** | UTF-8 BOM JSONC 配置 `PASS` + 3 类 BOM 炸弹 `FAIL` 检出；关联 worktree 钩子＋`config.worktree` 检出；`.codex/config.toml` 审计与 `bottle` 隔离切片收据链全绿 |
| `G2` MCP 锁定、TOML 与跨模型工具快照（`P09–P16`） | `8` | `0/8` | **`8/8`** | BOM + `.vscode/mcp.json` JSONC + `.codex/config.toml` 6 类风险检出；目录级自动发现＋联接点越界拦截；OpenAI／Gemini 声明 Rug-Pull 检出；`Python-Markdown` 切片链全绿 |
| `G3` 规则、`SKILL.md` 与多控制面后门门禁（`P17–P24`） | `8` | `0/8` | **`8/8`** | 5 类受保护控制面全发现；未审批 `SKILL.md`/`.codex/*` Diff `rc=2` 阻断；TOML 提权检出且中文 `严禁设置`/`禁止使用` 0 误报；三门禁红队联测与 `prepare_git_delivery.py` 全绿 |
| `G4` `oil-ui@6abfc51` 双语栈第二独立复用（`R01–R08`） | `8` | `0/8` | **`8/8`** | 原生 `SKILL.md` + `skills/oil-motion-effect/SKILL.md` `2` 文件 `0` 误报、投毒 Diff 检出 3 规则；`run_isolated_slice.sh` 跑通 `node --test` + `unittest` + 三门禁 + 5 下游验收器；`84/84` `-B -O` 自测 + `90/90` 固化公开语料全绿 |
| **合计** | **`32`** | **`0/32`** | **`32/32`** | 全程耗时 `60.92s`（纯离线确定性执行，`0` `assert` 节点，工作树零残留） |

## 4. 证据分层与未验证边界

- **他仓隔离工作树实做**：`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-oil/oil-ui@6abfc51` 隔离克隆及 `git worktree` 切片（串联 `docs/07`、`docs/21`、`docs/09`、`validate_task.py` 与 `prepare_git_delivery.py` 共 8 模块，`0/32` → `32/32`）。
- **公开语料离线重放**：`30` 例沙箱／工作区语料（`7/30` → `30/30`）、`28` 例 MCP 快照／配置语料（良性误报 `0/16`、对抗检出 `12/12`）、`32` 例规则语料（`16` 份真实 OSS 规则 2,793 行 `0/16` 误报、`0/4` 边界误报、`12/12` 对抗检出）全部 SHA-256 校验通过。
- **本仓样板自测**：三脚本内置无 `assert` 自测在 `python -B` 与 `python -B -O` 下均为 `28/28`（共 `84/84`）。
- **他仓采用与未验证项**：**他仓真实 CI 采用 = 0**；真实云端 MicroVM 内核逃逸测试、在线远端 MCP OAuth 2.1 + CIMD IdP 握手、闭源客户端在线规则／Skill 投毒复现与本轮独立第三方盲评均标为**「未验证 / 未评」**。
