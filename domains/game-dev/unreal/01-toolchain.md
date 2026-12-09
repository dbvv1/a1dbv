# Unreal AI 工具链

> 依据（核实截至 2026-10-15）：
> - Epic 官方文档 [MCP in Unreal Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor)（UE 5.8）、[UE 5.8 发布说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5-8-release-notes)、[5.8 发布帖](https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274)（含 5.8.1 修复记录）；
> - 克隆阅读了 Epic 的 [unreal-engine-skills-for-claude-code-plugin](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin)（3 个 Skill + SessionStart Hook）。
>
> 社区项目为直接克隆查看的最近提交日期和 README。

## 1. 官方：Unreal MCP（UE 5.8，实验性）🧪

UE 5.8（2026-06-17）在编辑器进程里内置了一个 MCP 服务器。插件在源码、`.uplugin` 和控制台命令里的名字是 `ModelContextProtocol`，插件浏览器里显示为 **Unreal MCP**。官方提醒：**实验性功能，很多特性不完整，API 和数据格式随时可能变化**。

### 1.1 架构

```
Claude Code / Codex / Cursor / Gemini CLI / VS Code
        │  HTTP + SSE（默认 127.0.0.1:8000/mcp，无认证）
        ▼
Unreal MCP（ModelContextProtocol 插件，在编辑器进程内）
        │  经游戏线程同步分发，异步工具的工作可重叠
        ▼
Toolset Registry ← AllToolsets（或只启用需要的工具集插件）
        │
        ├── 引擎自带工具集：SceneTools、ActorTools、MaterialInstanceTools、ObjectTools、
        │   蓝图、Niagara、Sequencer、Control Rig、GAS、自动化测试、Live Coding、
        │   MetaHuman Generator（5.8 新增）、动画助手工具集（5.8 新增）……
        └── 你自己写的工具集（Python 或 C++）
```

- **必须同时启用 `AllToolsets`**（或单独的工具集插件），否则服务器能启动但没有任何工具。
- **工具搜索默认开启**：`tools/list` 只返回 `list_toolsets`、`describe_toolset`、`call_tool` 三个元工具，Agent 按需发现。关掉后会一次性公开所有工具，“初始 schema 体积会大得多”。
- **同资产／有依赖的修改串行；独立调用仅在工具支持时并发。** 官方文档仍不建议重叠请求，较新的 [2026-09-17 官方 Skill](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin/blob/a6aa73ada02a9fb1f5415bec491f9942c519b297/skills/unreal-mcp/SKILL.md)允许安全独立并发并提醒异步操作会重叠、完成顺序不保证；保留这一区别，不把串行 dispatch 等同于整个作业串行。
- 默认开启遥测：`ModelContextProtocol.EnableAnalytics` 默认为 `true`，需要的话可以关掉。

### 1.2 配置步骤
先确认当前工程确实缺少交互式入口；已有 Editor Python／测试能完成就沿用。以下是经批准后的配置流程，不能用安装 Skill 成功代替引擎端检查。（见 [WP9 §11](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md#11-接入采用门槛版本安装与权限分别确认)）

1. 插件浏览器中启用 **Unreal MCP** 与任务所需的工具集，按提示启用依赖并重启。`AllToolsets` 是加载全部默认工具集的便利入口，不是必须全开的安全前提。
2. 默认按需启动；仅需持续连接时才在 Editor Preferences → General → Model Context Protocol 打开 **Auto Start Server**。按需可在控制台执行 `ModelContextProtocol.StartServer [port]`。命令行参数也可以：`-ModelContextProtocolStartServer`、`-ModelContextProtocolPort=N`。
3. 在控制台执行 `ModelContextProtocol.GenerateClientConfig ClaudeCode`，会在项目根目录写入 `.mcp.json`：
   ```json
   { "mcpServers": { "unreal-mcp": { "type": "http", "url": "http://127.0.0.1:8000/mcp" } } }
   ```
   - 支持的客户端名：`ClaudeCode`、`Cursor`、`VSCode`、`Gemini`、`Codex`、`All`；
   - JSON 配置会合并已有条目；**Codex 的 TOML 配置只写一次**，不会覆盖已有文件。
4. 在项目根目录启动 Agent。可选：用 5.8 的 **Terminal 插件**在编辑器里直接开终端跑 `claude`，需要先 `export TERM=xterm-256color`（Windows 用 `set`），否则输出会退化。

### 1.3 写自己的工具
- **Python**（推荐，大部分内置工具集就是 Python 写的）：在任意插件的 `Content/Python/` 下写一个继承 `unreal.ToolsetDefinition` 的类，用 `@unreal.uclass()` 装饰类，用 `@toolset_registry.tool_call` 装饰静态方法。**类型标注生成 JSON Schema，Google 风格的 docstring 成为工具描述**。
- **C++**：继承 `UToolsetDefinition`，类标 `UCLASS(BlueprintType, Hidden)`，方法标 `UFUNCTION(meta = (AICallable))`；不想公开的方法加 `meta = (AIIgnore)`。适合用到 Python 没暴露的功能、复杂的 `USTRUCT` 类型，或者调用很频繁的工具。
- 写完执行 `ModelContextProtocol.RefreshTools`，客户端重连。**MCP C++ 工具发现有专门限制：新增 `UFUNCTION` 工具须完整重启编辑器；`RefreshTools` 不代替这一步。** 这是工具注册契约，不外推为所有反射对象都不能 Reinstance，见 [官方 authoring 说明](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor)。
- 官方建议：一个工具只做一件事；返回结构化类型而不是自由文本。
- Epic 插件里的 `create-toolset` Skill 能生成脚手架，并给出四条设计原则（Clean、Complete、Composable、DRY，见 [01 引擎对比](../01-engine-integration.md#22-unreal几百个工具藏在工具搜索后面)）。

### 1.4 一个容易被忽略的能力：打包后的游戏也能跑 MCP
插件分三个模块，其中 `ModelContextProtocol` 和 `ModelContextProtocolEngine` 是**运行时模块**。**打包（cooked / shipping）后的游戏可以在启动时调用 `IModelContextProtocolModule::StartServer()` 托管 MCP 服务器**。工具要用 `IModelContextProtocolModule::AddTool()` 显式注册，这种情况下工具不经过工具搜索，会直接全部公开。

**🧪 仅在打包版缺少必要观察或动作入口时评估**：先复用现有自动化测试与调试入口；需要时在开发版或测试版注册“导出游戏状态、注入玩家动作、加载测试场景”等窄工具，不因支持 MCP 就改造整套试玩架构。工具调用也不等于真实设备输入或体验已通过，按 [02 验证与试玩](../02-verification-and-playtesting.md) 的待证事实选择验证。 ⚠️ 不要把它打进正式发行版：没有认证。

### 1.5 已知限制（官方）
- 只支持 HTTP 和 SSE，**不支持 stdio 和 WebSocket**；
- 默认只接受本机连接，拒绝非回环的 Origin，**没有认证层**；
- 内置工具集没有提供 MCP 的 Resources 和 Prompts；
- 5.8.1 修复了 `tools/call` 响应分帧并在工具脚本执行期禁用事务；此后官方陆续发布至 **5.8.4 Hotfix（2026-11-03）**（修复状态机深层嵌套分配、Sequencer 崩溃与本地化序列化问题，见[官方 Hotfix 列表](https://forums.unrealengine.com/tag/hotfix/11407)）。Epic 同时明确 UE 5.8 是转向 UE6 前最后一个计划内的 UE5 大版本，**新接入请直接锁定 5.8.4 及后续维护补丁。**

### 1.6 调试
- Output Log 里的 `LogModelContextProtocol`（`Log LogModelContextProtocol Verbose` 提高详细程度）；
- 用官方的 MCP Inspector（`npx @modelcontextprotocol/inspector`）直连 `http://127.0.0.1:8000/mcp`，绕过 Agent 检查工具 schema 和返回值。

## 2. 官方：Epic 的 Claude Code 插件 ✅（配合 Unreal MCP 使用）

```
/plugin install unreal-engine-skills-for-claude-code@claude-plugins-official
```
团队可以在 `.claude/settings.json` 里写 `"enabledPlugins": {"unreal-engine-skills-for-claude-code@claude-plugins-official": true}`，信任项目的成员会被提示自动安装。

| 组成 | 作用 |
|---|---|
| `unreal-mcp` Skill | 发现工具 → `describe_toolset` → `call_tool` 的流程；五条安全规则（先存盘、等编译、控制并发冲突、检查结果、留意 PIE）；先查项目注册的 Agent Skill |
| `create-toolset` Skill | 写新工具集（C++ 或 Python）的规范和测试要求 |
| `unreal-skill` Skill | 写**引擎内的 Agent Skill**（UAsset 或 Python 类），供编辑器里的 Agent 通过 `AgentSkillToolset` 加载 |
| SessionStart Hook | 从当前目录向上找 `.uproject`，注入“这是 UE 项目，遵循 UE 约定”的提示，并提醒是否需要生成 `.mcp.json`；需要 bash（Windows 用 Git Bash 或 WSL） |

可选的**代理**（`Engine/Plugins/Experimental/ModelContextProtocol/Extras/Proxy`）：编辑器重启时保持客户端会话不断开。注意：代理在线不代表 Unreal 可达，要用只读工具调用确认。

## 3. 5.8 里其他和 AI 工作流相关的功能

| 功能 | 状态 | 和 AI 的关系 |
|---|---|---|
| **Sandboxes** | 5.8 新增 | 隔离的工作区：在里面随便改，只把想保留的改动合回项目，可以导出给同事。**很适合让 Agent 做探索性修改**，不污染主项目和版本控制 |
| Terminal 插件 | 5.8 | 编辑器内终端，可以直接跑 Claude Code |
| Editor Python 脚本 | 成熟 | MCP 工具集和批处理的基础；5.8 新增 `CreateAsset` 的 `bOverwriteExisting` 等**方便自动化**的选项 |
| Learning Agents | 持续更新 | 用强化学习或模仿学习训练 NPC（运行时 AI，不是编码辅助） |
| NNE（Neural Network Engine） | 5.8 升级到 ONNX Runtime 1.24.3 | 在游戏里运行 ONNX 模型（比如本地的决策模型，见 [03](../03-generative-ai-in-games.md#2-游戏运行时的-ai)） |
| MetaHuman Animator | 5.8 支持单个摄像头的无标记全身和面部动捕 | 资产管线 |
| MetaHuman Generator 工具集 | 5.8 新增 | Agent 可以通过 MCP 创建 MetaHuman、调肤色、眼睛颜色和体型 |

## 4. Epic 在 UEFN（堡垒之夜创作）上的 AI 功能

**和 UE 主线不是同一条产品线，但代表 Epic 的方向**：
- **Conversations**（原名 Persona device，2026-04 的 v40.20 作为实验功能上线）：玩家可以用麦克风和 NPC 实时对话。报道称角色逻辑由 Google 的模型驱动、语音用 ElevenLabs，Verse API 可以让 AI 角色记住玩家行为、按语音指令开门、动态调整难度。
- **Epic Developer Assistant**：帮助编写 Verse 代码的助手（2025 年 Beta），当前状态未确认。

## 5. 社区方案

| 项目 | 提交／核实时间 | 说明 | 评级 |
|---|---|---|---|
| [Natfii/UnrealClaude](https://github.com/Natfii/UnrealClaude) | 2026-10-14 核固定源码 | 声明 UE 5.7、Windows／Linux／macOS（Apple Silicon）；需自行按平台和引擎版本构建，不能外推支持 5.5／5.6。插件及桥分别核许可与权限，见下文 | 👀 **确需编辑器内面板或实时桥时评估** |
| [maystudios/claude-skills](https://github.com/maystudios/claude-skills) | 2026-08 | 作者在发行 UE 5.7 游戏的过程中积累的 Skill：GAS、UE5 最佳实践（Enhanced Input、StateTree、PCG、CommonUI、World Partition）、第三方库集成、PCG Python、从 C++ 生成蓝图 `.uasset` | 🧪 当作参考读，挑需要的 |
| [flopperam/unreal-engine-mcp](https://github.com/flopperam/unreal-engine-mcp) | 2026-06 | 团队已被 Aura 收购，后续更新转到 Aura | 👀 |
| [chongdashu/unreal-mcp](https://github.com/chongdashu/unreal-mcp) | **2025-04** | 早期最流行的方案之一，已停止更新 | ⛔ 有官方 MCP 后不建议新用 |
| [boocs/unreal-clangd](https://github.com/boocs/unreal-clangd) | 2026-06 | VS Code 的 clangd 配置扩展；作者提到 **5.8 预编译版不再附带引擎源码的 response 文件**，影响对引擎源码的支持 | 🧪 用 VS Code 时参考 |

**UnrealClaude 的脚本审批不等于宿主只读。** 固定源码中，脚本自动批准默认关闭，但内置聊天启动配置同时设置跳过 Claude 权限并允许 Write／Edit／Bash；两层不能相互替代。采用前先审查目标快照的宿主与桥权限，不能仅因有脚本弹窗就认为所有修改都逐次批准。插件为 MIT；锁定桥子模块另加可见署名及集成披露条件，不能笼统当纯 MIT，且不替代引擎及模型服务条款；源码快照不是已验证的发行包。（固定源码、采用反例及局限见 [WP9 §11](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md#11-接入采用门槛版本安装与权限分别确认)）

## 6. IDE 和代码智能

| 方案 | 说明 |
|---|---|
| **JetBrains Rider** | 理解 UBT、反射宏，和 Live Coding 配合好；社区常见组合是“Rider 负责调试和导航，Claude Code 在终端里写代码” |
| Visual Studio + Visual Assist | 传统方案 |
| VS Code / Neovim + clangd | 用 UBT 的 `GenerateClangDatabase` 模式生成 `compile_commands.json`；需要先完整编译一次（否则缺少 UHT 生成的头文件）；clangd 版本要和引擎要求的 LLVM 版本对应 |

**对 Agent 最重要的一点**：Claude Code 的 LSP 插件能否正确解析 UE 代码，取决于 `compile_commands.json` 是否正确。如果解析不了，**退而求其次的可靠方法是让 Agent 直接 grep 引擎头文件**（安装版在 `Engine/Source` 下有头文件）确认 API。

## 7. 选型建议

| 场景 | 推荐 |
|---|---|
| UE 5.8+，用 Claude Code / Codex | 已有脚本／编译测试满足就沿用；缺交互式入口再评估 Unreal MCP（先满足 5.8.1+ 修复前提）和所需工具集；缺 Claude 领域知识再加 Epic Skill 插件 |
| UE 5.5–5.7 | 先用 Editor Python 与通用编译测试；UnrealClaude 仅作 5.7 的条件候选，5.5／5.6 兼容须另证，不因该桥未确认就否定既有引擎能力 |
| 需要 Agent 测打包后的游戏 | 在开发版里用 `IModelContextProtocolModule` 注册测试工具（见 1.4 节） |
| CI | `RunUAT BuildCookRun` + 命令行自动化测试（见 [02](02-large-project-guide.md#4-测试)） |

> ⚠️ 不要同时启用多个连接同一个编辑器的 MCP（官方 + 社区）：工具重复，Agent 容易选错，上下文也会膨胀。

### 7.1 `UnrealEditor-Cmd` 批处理 Python 退出码守卫与 `index.json` 结果解析

**UE 无头执行 Editor Python 脚本时，若脚本内部只调用 `unreal.log_error(...)` 而未显式抛出未捕获异常或非零 `sys.exit(1)`，进程可能以 `0` 退出造成 CI 假绿；同样，`Automation RunTest` 导出的 `Saved/Automation/Reports/index.json` 必须检查 `failed` 与实际执行用例数 `total > 0`（防止过滤词拼错跑了 0 个测试也退出 0！）。**

可直接复用的 UE 5.8 自动化测试报告强校验器（`scripts/verify_ue_automation_report.py`）：

```python
#!/usr/bin/env python3
"""强校验 Unreal Automation Report index.json：拦截 0 用例空跑假绿与失败项。"""
import json
from pathlib import Path
import sys


def verify_report(report_dir: Path, min_expected_tests: int = 1) -> int:
    idx_path = report_dir / "index.json"
    if not idx_path.is_file():
        print(f"[ERROR] Missing UE automation report: {idx_path}", file=sys.stderr)
        return 2

    # UE 导出的 index.json 可能携带 UTF-8 BOM，必须使用 utf-8-sig 读取
    data = json.loads(idx_path.read_text(encoding="utf-8-sig"))
    succeeded = int(data.get("succeeded", 0)) + int(data.get("succeededWithWarnings", 0))
    failed = int(data.get("failed", 0))
    not_run = int(data.get("notRun", 0))
    total = succeeded + failed + not_run

    if total < min_expected_tests:
        print(
            f"[ERROR] Filter matched {total} tests (< {min_expected_tests}); check Automation RunTest filter spelling!",
            file=sys.stderr,
        )
        return 3

    failed_entries = [
        {"name": t.get("fullTestPath"), "state": t.get("state"), "entries": t.get("entries", [])[:3]}
        for t in (data.get("tests") or [])
        if t.get("state") not in {"Success", "SuceededWithWarnings"}
    ]
    summary = {"total": total, "succeeded": succeeded, "failed": failed, "not_run": not_run}
    print(json.dumps({"summary": summary, "failures": failed_entries}, ensure_ascii=False, indent=2))
    return 1 if (failed > 0 or not_run > 0) else 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("Saved/Automation/Reports")
    sys.exit(verify_report(target))
```

## 8. 二次资产导入：先定覆盖策略，再选 Agent 入口

**✅ 批处理优先复用 Editor Python 与现有 importer；🧪 按目标格式评估 Interchange。** [官方 Interchange](https://dev.epicgames.com/documentation/unreal-engine/importing-assets-using-interchange-in-unreal-engine?lang=en-US)已有 pipeline stack、Python 示例与材料／骨架冲突预览。已有脚本足够就不自建 MCP，不因“支持自动化”重建被 Blueprint/场景引用的资产。

- [UAssetImportTask](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Editor/UnrealEd/UAssetImportTask)把替换资产与替换导入设置分开；走 Interchange 时 task 的 DestinationName 被忽略，名称需在 pipeline 配置。异步导入等待完成再读实际输出。
- [FImportAssetParameters](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/InterchangeEngine/FImportAssetParameters)可指定 ReimportAsset、来源索引和 OverridePipelines；不要把不同参数类型的同名字段当同一契约。
- [重导入策略](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/InterchangeCore/EReimportStrategyFlags)可选择只换源数据、重应用 pipeline 属性，或保留上次导入以来编辑器修改过的属性。程序员在引擎内调整过的材料、碰撞或挂点应明确归属，再回读真实结果。

- **旧骨骼FBX跨导入器二改失败，先比较路由与补丁。** 命中UE-325794的旧版本可用 `Interchange.FeatureFlags.Import.FBX false` 仅回退FBX，无须禁整个插件；官方目标修复为5.7。5.7的legacy路径另有UE-349466，列入5.7.2热修，故不长期锁旧入口或自动删除重建骨架。先保旧资产，验实际层级和动画引用；具体回执与局限见[WP9 §4.3](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md#43-修复链与反例不能抹平到最新版已好)。

注意这些策略不保证材料槽、骨架或动画改名后的语义合并，官方指南仍将 FBX Interchange 标为实验性；引擎／importer 迁移须与普通替换分开，详见 [WP9 研究](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md)。
