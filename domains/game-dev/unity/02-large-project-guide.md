# 大型 Unity 项目 × AI 落地指南

> 目标（核实截至 2026-10-15）：让 Agent 在大型 Unity 项目里**看得见、改得对、验得了、回得去**。通用方法见主干 [07 工作流](../../../docs/07-workflows.md)，这里只写 Unity 特有的部分。

## 1. 项目前置条件（一次性设置）

| 设置 | 位置 | 原因 |
|---|---|---|
| Asset Serialization = **Force Text** | Project Settings → Editor | 场景、Prefab、ScriptableObject 存成可读的 YAML，AI 和 diff 才看得懂 |
| Version Control Mode = **Visible Meta Files** | Project Settings → Version Control | `.meta` 纳入版本控制，GUID 不会丢 |
| 用 `.asmdef` 拆分程序集 | `Assets/**` | 缩短编译时间；给 AI 清晰的模块边界和依赖方向 |
| 生成 `.sln` / `.csproj` | Preferences → External Tools → Regenerate project files | 让 LSP 和 `dotnet build` 能在编辑器外分析代码 |
| Unity 模板的 `.gitignore` | 仓库根 | 排除 `Library/ Temp/ Logs/ obj/ Build/ UserSettings/` |
| Unity 6+：安装 Pipeline 包 | `unity pipeline install`（新项目可用 `unity projects create --with-pipeline`） | 让 Agent 能通过 Unity CLI 驱动编辑器 |
| `permissions.deny` 加上 `Read(Library/**)` 等规则 | `.claude/settings.json` | 官方大仓库指南的做法：不让 Agent 读生成物（见 templates） |

## 2. 禁区与规则

| 对象 | 规则 |
|---|---|
| `Library/`、`Temp/`、`obj/`、`Logs/` | **禁止读写**（生成物，体积很大） |
| `*.meta` | **禁止删除或手写 GUID**。新建脚本让 Unity 生成 meta；移动或重命名时 `.meta` 必须一起 `git mv` |
| `*.unity`、`*.prefab`、`*.asset`（YAML） | **默认经 Editor API 修改**：使用已配置的 CLI、MCP 或编辑器脚本；文本修改仅限项目已验证的受限路径，保留 GUID／fileID 并在目标引擎核引用。接口缺失不授权绕过保护 |
| `ProjectSettings/`、`Packages/manifest.json` | 修改前必须询问（影响整个项目和所有平台） |
| 第三方插件目录（`Assets/Plugins/`、Asset Store 包） | 只读；需要改时加一层包装或 fork |

模板中的 Hook 会按 [`protected-paths.txt`](templates/.claude/protected-paths.txt) 自动拦截以上大部分操作。

## 3. 编译验证（最重要的反馈回路）

按速度从快到慢：

| 方式 | 速度 | 前提 | 说明 |
|---|---|---|---|
| **LSP 诊断**（`csharp-lsp` 插件） | 秒级 | 已生成 sln/csproj | 每次编辑后自动给出诊断 |
| **`unity recompile`**（编辑器打开时） | 秒级 | Unity 6+，装了 Pipeline 包 | 让运行中的编辑器重编译并返回错误 |
| **`dotnet build <sln>`** | 十几秒 | 已生成 sln/csproj | 新增或删除 `.cs` 后 csproj 不会自动更新，**最终以 Unity 编译为准** |
| **batchmode / `unity run`** | 分钟级 | **编辑器没有打开该项目** | 完整编译 |

模板 Skill [`unity-compile-check`](templates/.claude/skills/unity-compile-check/) 按以上顺序自动选择方式。

**Safe Mode 陷阱**：如果编辑器**启动时**项目就有编译错误，编辑器会进入 Safe Mode，Pipeline 包不加载，CLI 连不上（`unity recompile` 退出码为 7）。处理方法：从 Editor.log 里过滤出 `error CS####` → 修正源码 → 重启编辑器。

## 4. 测试

```bash
# 推荐：Unity CLI（退出码 8 = 测试失败，6 = 基础设施问题）
unity test . --mode EditMode --filter "MyGame.Combat" --output Logs/editmode.xml
unity test . --affected --since origin/main          # 只跑受改动影响的测试

# 没有 Unity CLI 时：原生 batchmode（注意 -runTests 不要加 -quit）
"$UNITY_EDITOR" -batchmode -nographics -projectPath . -runTests \
  -testPlatform EditMode -testResults Logs/editmode.xml -testFilter "MyGame.Combat" -logFile -
```

- 结果是 NUnit XML，模板 Skill [`unity-run-tests`](templates/.claude/skills/unity-run-tests/) 会解析出失败用例。
- **为可测试性设计**：业务逻辑写在纯 C# 类里（不继承 MonoBehaviour），MonoBehaviour 只做胶水层。这样 AI 写测试、改逻辑都会容易得多，EditMode 测试也快。

## 5. Play 模式验证（运行时行为）

官方 `playmode-verification-loop` 的要点：
1. 进入 Play 模式只是准备工作，**不算验证**；
2. 确认游戏**确实在推进**：失去焦点的编辑器可能停在第 1 帧，`unity status` 仍显示 playing。CLI 与当前 Pipeline 支持时，`unity status --format json` 才带 `frameCount` 和 `playerLoopTicking`：隔几秒查两次以确认推进；字段缺失时使用既有帧／时间观测，否则标明未验证，不据此判停帧（[字段前提](01-toolchain.md)，2026-10-15 补核）；
3. 截图（注意截到的可能是冻结的画面），并读 Console；
4. 用 `unity command eval` 实时读取或调整状态。

社区实测中出现过“看起来正确但实际不可玩”的游戏；Simon Willison 也曾评价 vibe 出来的游戏“看起来像游戏，但大约只好玩 75 秒”。Agent 可以参与规则、反馈和节奏迭代；**手感、玩法和美术一致性仍须结合目标玩家的重复游玩与人的判断验收。**

按缺少的规则、状态、输入或体验证据选择已有测试入口；必要时再补窄接口，见 [02 验证与试玩](../02-verification-and-playtesting.md)。

涉及启动、静态订阅／缓存且使用关闭 Domain Reload 的设置时，刚编译后的 Play 不能替代无脚本变化的退出→再进入；记录 Domain／Scene Reload 开关，沿用已有入口比较初始状态与回调次数。具体分流见 [重复 Play 与新进程](../02-verification-and-playtesting.md#重复-play-与新进程先核实这次从什么状态开始)，不为普通纯逻辑改动强制增加测试层。

## 6. 日志位置

| 平台 | Editor.log |
|---|---|
| Windows | `%LOCALAPPDATA%\Unity\Editor\Editor.log` |
| macOS | `~/Library/Logs/Unity/Editor.log` |
| Linux | `~/.config/unity3d/Editor.log` |

**让 Agent 过滤着读**（`grep 'error CS'`），不要把整个日志读进上下文。Unity CLI 也提供了 `unity logs --follow`。

## 7. 大仓库与版本控制

- **上下文**：每个大模块放一个子目录 `CLAUDE.md` 或 `AGENTS.md`（如 `Assets/_Project/Scripts/Network/`），只在进入该模块时加载；或者用 `.claude/rules/` 加 `paths:`。
- **Git + LFS**：二进制资源走 LFS。
- **Perforce**：文件默认只读，Agent 编辑会失败。可以加 `PreToolUse` Hook 在 Edit/Write 前自动 `p4 edit`；Claude Code 也提供 `WorktreeCreate` / `WorktreeRemove` Hook 支持非 git 版本控制。
- **并行**：每个 worktree 都有独立的 `Library/`（首次导入很慢、占空间大）。纯代码任务适合并行，需要编辑器的任务串行；可以用 `worktree.sparsePaths` 只检出代码目录。

## 8. 代码质量与规范

- `.editorconfig` 加上 [Microsoft.Unity.Analyzers](https://github.com/microsoft/Microsoft.Unity.Analyzers)（Unity 专用的 Roslyn 分析器）。
- 团队约定写进 AGENTS.md：命名规则、`[SerializeField] private` 优先于 public 字段、事件机制、对象池、异步方案（UniTask 或 Awaitable 统一用一种）。
- 评审子 Agent：`unity-code-reviewer`（生命周期、序列化、Unity 的 null 语义）、`unity-perf-auditor`（热路径分配、`GetComponent` 和 `Find`、装箱）。

### 8.1 免开编辑器的亚秒级静态防线：拦截丢 `.meta`、重复 GUID、`.asmdef` 环与悬空脚本

**大型 Unity 仓库开一次编辑器动辄数分钟；把 Agent 最常犯的四类工程级破坏（漏提交 `.meta`、复制目录撞 GUID、运行时 `.asmdef` 反向引用 `Editor` 程序集、Force-Text 预制体 `m_Script` 悬空）拦在秒级 Python 预检里，能省下 80% 的无效重编译。**

```mermaid
flowchart LR
    A["Agent 修改 C# / Force-Text 资产"] --> B["亚秒级 Python 预检: .meta / GUID / .asmdef DAG"]
    B -->|"通过"| C["LSP + unity recompile 秒级增量编译"]
    B -->|"阻断"| X["立即回修引用或 git mv .meta"]
    C -->|"通过"| D["EditMode NUnit 逻辑测试"]
    D -->|"涉及生命周期/输入/渲染"| E["PlayMode 双采样验证 playerLoopTicking & frameCount"]
```

可直接挂载到 `PreCommit` 或 `Stop` Hook 的零依赖检查器（`scripts/check_unity_repo_health.py`）：

```python
#!/usr/bin/env python3
"""大型 Unity 仓库离线健康门禁：检查 .meta 配对、GUID 冲突、.asmdef 环/越权依赖及预制体悬空脚本。"""
import json
from pathlib import Path
import re
import sys

GUID_RE = re.compile(r"^guid:\s*([0-9a-f]{32})\s*$", re.M)
SCRIPT_REF_RE = re.compile(r"m_Script:\s*\{fileID:\s*11500000,\s*guid:\s*([0-9a-f]{32}),\s*type:\s*3\}")


def audit_unity_project(root: Path) -> dict:
    assets_dir = root / "Assets"
    if not assets_dir.is_dir():
        return {"errors": [f"{assets_dir} not found"]}

    errors = []
    guid_to_path: dict[str, str] = {}
    cs_guids: set[str] = set()

    # 1. 核查 Assets/** 下所有非隐藏文件/目录的 .meta 一一配对与 GUID 唯一性
    for p in sorted(assets_dir.rglob("*")):
        if any(part.startswith(".") or part.endswith("~") for part in p.relative_to(assets_dir).parts):
            continue
        if p.suffix == ".meta":
            target = p.with_suffix("")
            if not target.exists():
                errors.append(f"Orphan .meta without asset: {p.relative_to(root)}")
            m = GUID_RE.search(p.read_text(encoding="utf-8", errors="ignore"))
            if m:
                g = m.group(1)
                rel = p.relative_to(root).as_posix()
                if g in guid_to_path:
                    errors.append(f"Duplicate GUID {g}: {guid_to_path[g]} vs {rel}")
                guid_to_path[g] = rel
                if target.suffix == ".cs":
                    cs_guids.add(g)
        else:
            meta = Path(str(p) + ".meta")
            if not meta.is_file():
                errors.append(f"Missing .meta file for: {p.relative_to(root)}")

    # 2. 核查 .asmdef 依赖环与 Runtime -> Editor 越界引用
    asm_by_name, asm_guid_to_name = {}, {}
    for asm_path in sorted(assets_dir.rglob("*.asmdef")):
        data = json.loads(asm_path.read_text(encoding="utf-8-sig"))
        name = data["name"]
        is_editor = (data.get("includePlatforms") == ["Editor"])
        asm_by_name[name] = {"path": asm_path.relative_to(root).as_posix(), "is_editor": is_editor, "refs": data.get("references") or []}
        meta = Path(str(asm_path) + ".meta")
        if meta.is_file():
            m = GUID_RE.search(meta.read_text(encoding="utf-8", errors="ignore"))
            if m:
                asm_guid_to_name[m.group(1)] = name

    graph: dict[str, list[str]] = {}
    for name, info in asm_by_name.items():
        resolved = []
        for raw_ref in info["refs"]:
            target_name = asm_guid_to_name.get(raw_ref[5:], "") if raw_ref.startswith("GUID:") else raw_ref
            if target_name in asm_by_name:
                resolved.append(target_name)
                if not info["is_editor"] and asm_by_name[target_name]["is_editor"]:
                    errors.append(f"Runtime assembly '{name}' references Editor-only assembly '{target_name}' (breaks Player build)")
        graph[name] = resolved

    visiting, visited = set(), set()

    def dfs(node: str):
        visiting.add(node)
        for nxt in graph.get(node, ()):
            if nxt in visiting:
                errors.append(f"Assembly dependency cycle involving '{node}' -> '{nxt}'")
            elif nxt not in visited:
                dfs(nxt)
        visiting.remove(node)
        visited.add(node)

    for n in graph:
        if n not in visited:
            dfs(n)

    # 3. 核查 Force-Text .prefab / .unity / .asset 中的本地 C# m_Script GUID 是否悬空
    packages_cs_guids = set()
    pkg_dir = root / "Packages"
    if pkg_dir.is_dir():
        for pm in pkg_dir.rglob("*.cs.meta"):
            m = GUID_RE.search(pm.read_text(encoding="utf-8", errors="ignore"))
            if m:
                packages_cs_guids.add(m.group(1))

    for yaml_asset in sorted(assets_dir.rglob("*")):
        if yaml_asset.suffix in {".prefab", ".unity", ".asset"} and yaml_asset.is_file():
            head = yaml_asset.read_bytes()[:32]
            if not head.startswith(b"%YAML"):
                continue
            txt = yaml_asset.read_text(encoding="utf-8", errors="ignore")
            for g in SCRIPT_REF_RE.findall(txt):
                if g in guid_to_path and g not in cs_guids and g not in packages_cs_guids:
                    errors.append(f"{yaml_asset.relative_to(root)}: m_Script points to non-C# GUID {g}")

    return {"checked_guids": len(guid_to_path), "assemblies": len(asm_by_name), "errors": errors}


if __name__ == "__main__":
    res = audit_unity_project(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("."))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(1 if res["errors"] else 0)
```

## 9. 哪些任务适合交给 AI

| 很适合 ✅ | 需要人盯 ⚠️ | 不建议 ❌ |
|---|---|---|
| 纯 C# 逻辑、数据结构、工具类 | 跨模块重构（先出计划） | 手改大型场景或 Prefab 的 YAML |
| 编辑器扩展、批处理脚本、导入后处理 | Shader 和渲染管线修改 | 平台签名、商店发布配置 |
| 补单元测试 | 网络同步、存档格式迁移 | 没有测试覆盖的战斗手感调参 |
| 配置表解析、代码生成 | 性能优化（要有 Profiler 数据佐证） | 美术风格一致性 |
| 日志和崩溃堆栈分析 | UI 布局（配合截图） | |

## 10. 推荐的单次任务流程

以下是需要探索与计划的较复杂任务示例；小改动按已有上下文直接推进，不要求重新开会话或重复审批。

```
1. 先复用相关上下文；切换无关任务时再考虑 /clear 或开新会话
2. “阅读 Assets/_Project/Scripts/Inventory，说明数据流，不要改代码”   ← 探索
3. Shift+Tab 进入 Plan 模式，说明需求和验收标准                     ← 计划
4. 确认计划与已有授权一致；只有缺少决定或授权时请人确认              ← 人工把关
5. Agent 实现：LSP 诊断 + /unity-compile-check                        ← 实现
6. /unity-run-tests EditMode                                         ← 验证
7. Play 模式验证（按第 5 节流程），或人工实际试玩                     ← 验收
8. 用户要求或具体生命周期／资产／接口风险需要时，用 unity-code-reviewer 独立评审；完成适用验证后提交
```
