# 大型 Unreal 项目 × AI 落地指南

> 目标与 Unity 指南一致（核实截至 2026-10-15）：让 Agent 在大型 UE 项目里**看得见、改得对、验得了、回得去**。通用方法见主干 [07 工作流](../../../docs/07-workflows.md)，这里只写 UE 特有的部分。
> 命令行用法来自 Epic 官方文档；Build.bat 的参数和目录约定属于 UE 开发的通用做法，请以你的引擎版本为准。

## 0. UE 和 Unity 在 AI 落地上的三个根本差异

1. **资产是二进制的**：`.uasset` / `.umap` 无法用文本工具读改，只能通过编辑器（MCP、Editor Python、编辑器工具）操作。
2. **逻辑分散在 C++ 和蓝图里**：源码可直接检索；蓝图需要核对已配置工具能读取的图、属性和编译结果，不能由二进制格式推定不可见。
3. **本指南的保守编译循环分两档**：
   - 只改 `.cpp` 函数体：Live Coding，秒级；
   - 改头文件、反射宏（`UPROPERTY`、`UFUNCTION`）、新增类或模块：完整编译并重启编辑器，分钟级。

所以 UE 项目的 AI 化，先**保留现有 C++／蓝图分工，沿用已有读改与验证入口，缺能力时收窄任务**，不默认迁移逻辑。蓝图工具的依据与覆盖局限见 [03 第 6 节](03-engine-fundamentals.md#6-蓝图与-c-的分工)（2026-10-14 核实）。

## 1. 项目前置条件（一次性设置）

| 设置 | 原因 |
|---|---|
| **写明现有 C++／蓝图职责及验证入口** | 蓝图修改前核对具体工具 schema、状态回读与编译能力；入口不足时停下相关自动修改，不为 Agent 可读性重写工程 |
| 数据用 **DataTable（可导入导出 CSV / JSON）** 和 Data Asset | 文本格式的数据源 Agent 能直接读改，导入步骤可以脚本化 |
| 按功能拆**模块**（`.Build.cs`）和插件 | 缩短编译时间；给 Agent 清晰的边界和依赖方向 |
| 生成 IDE 项目文件和 `compile_commands.json` | 让 LSP / clangd 能分析代码（见 [01 第 6 节](01-toolchain.md#6-ide-和代码智能)） |
| **告诉 Agent 引擎源码在哪里** | UE API 版本间变化大，模型常写出旧 API；“不确定就去 grep 引擎头文件”是最有效的防幻觉手段 |
| 沿用已有 Editor Python／项目接口；确有缺口再评估 Unreal MCP | 按 [01 工具链](01-toolchain.md)核对版本，只启用任务所需工具集，不默认 All Toolsets 或安装插件 |
| 版本控制：Perforce 或 Git + LFS | UE 团队普遍用 Perforce；Git 需要 LFS 管理 `.uasset` |

## 2. 禁区与规则

| 对象 | 规则 |
|---|---|
| `Binaries/`、`Intermediate/`、`DerivedDataCache/`、`Saved/`（日志除外）、插件下的 `Binaries/`、`Intermediate/` | **禁止读写**（生成物，体积很大）。`Saved/Logs/` 可以读 |
| `*.uasset`、`*.umap` | **禁止用文本工具编辑**（二进制，会直接损坏）。通过 MCP 或 Editor Python 修改 |
| `Config/*.ini`、`*.uproject`、`*.uplugin`、`*.Target.cs` | 修改前必须询问（影响整个项目、所有平台或构建） |
| 第三方代码（`Plugins/` 下的商城插件、`ThirdParty/`） | 只读；需要改时加包装层 |
| 引擎源码（源码版） | 默认只读；改引擎是单独的决策 |

模板中的 Hook 会按 [`protected-paths.txt`](templates/.claude/protected-paths.txt) 自动拦截。

## 3. 编译验证

按速度从快到慢：

| 方式 | 速度 | 适用 | 说明 |
|---|---|---|---|
| LSP / clangd 诊断 | 秒级 | 有正确的 `compile_commands.json` | 宏多，误报不少，仅作参考 |
| **Live Coding**（编辑器开着） | 秒级到十几秒 | **只改了 `.cpp` 函数体** | 通过 MCP 调用 `LiveCodingToolset.CompileLiveCoding`，它会阻塞到编译完成并返回 MSVC 诊断 |
| **UBT 命令行编译**（编辑器关着） | 分钟级 | 改了头文件、反射宏，新增类、模块，或者在 CI 里 | 模板脚本 [`ue-build`](templates/.claude/skills/ue-build/) |
| 完整打包（BuildCookRun） | 十几分钟到小时级 | 发布前、CI | 包括 Build、Cook、Stage、Package、Deploy、Run 几个阶段 |

**两个常见的坑**：
- **Live Coding 开着时，命令行 UBT 会拒绝编译**（提示 Live Coding 处于活动状态）。模板脚本会识别这种情况，提示 Agent 改用 MCP 的 Live Coding，或者先关掉编辑器。
- **反射声明／类布局改变时，默认走完整编译并重启。** [UE 5.8 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime)说明 Object Reinstancing 可替换含反射宏的对象；维护者仍须通过重载完成委托更新指针或使缓存失效。没有这项维护契约时，不把热编译成功当验收。新增 MCP C++ 工具的 `UFUNCTION` 仍须按[工具注册的专门限制](01-toolchain.md#13-写自己的工具)重启，不能用一般重实例化能力代替。

## 4. 测试

UE 自带 Automation Test Framework（推荐用 Automation Spec 写 BDD 风格的测试）。Epic 文档给出的命令行用法：

```bash
# Windows：UnrealEditor-Cmd.exe；macOS / Linux：UnrealEditor
UnrealEditor-Cmd.exe MyGame.uproject \
  -ExecCmds="Automation RunTest MyGame.Combat;Quit" \
  -unattended -nopause -NullRHI -log \
  -ReportExportPath="Saved/Automation/Reports"     # 生成 JSON（index.json）和 HTML 报告
# 过滤方式：Test1+Test2；前缀 MySet.MySubSet；分组 Group:MyGroup
# -ResumeRunTest：配合 -ReportExportPath，从第一个未运行的测试继续（崩溃后恢复）
```

模板脚本 [`ue-run-tests`](templates/.claude/skills/ue-run-tests/) 会运行上面的命令，并从 `index.json` 中提取失败用例。

**为可测试性设计**：
- 已采用 C++ 的独立游戏规则可写成**不依赖 World 的类或函数**，便于 Automation Spec 直接测试；不据此要求现有蓝图迁移；
- 需要 World 的测试用 Functional Test（在测试关卡里放置测试 Actor），成本更高，用于关键流程。

## 5. 运行时验证（PIE 与打包版）

按 [02 验证与试玩](../02-verification-and-playtesting.md) 的待证事实选路；优先已有测试与调试入口，缺少必要观察时再选下列能力：

| 所需观察 | UE 中的做法 |
|---|---|
| 状态导出 / 输入注入 | 写一个**测试工具集**（Python 或 C++ `AICallable`）：`GetGameState`、`PerformAction`、`LoadScenario`；也可以用 `Exec` 函数或控制台命令 |
| 编辑器内试玩 | 通过 MCP 启动和停止 PIE。注意 **PIE 运行时很多编辑器工具的行为会变**（官方安全规则） |
| **打包版试玩** | 在开发版里用 `IModelContextProtocolModule::StartServer()` 托管 MCP，用 `AddTool()` 注册测试工具，让 Agent 直接玩打包后的游戏。**不要带进正式发行版** |
| 大规模自动化 | Gauntlet（UE 的自动化测试编排框架），适合 CI 中跑多客户端、多平台 |
| 性能 | Unreal Insights 采集 trace，让 Agent 读导出的统计，而不是读截图 |

**`.cpp` 构造默认值修改例外**：已有实例不会因 Live Coding 自动取得新值；先查当前实例和资产覆盖，再用完整构建后的新进程复核初始化，别继续改业务函数迁就旧对象。涉及重实例化的缓存还要核退出路径，详见 [重复 Play 与新进程](../02-verification-and-playtesting.md#重复-play-与新进程先核实这次从什么状态开始)。普通函数体改动仍可沿用已有测试，无须一律打包。

## 6. 日志

- 项目日志：`Saved/Logs/<项目名>.log`；
- **让 Agent 过滤着读**：`grep -E "Error|Warning: .*Ensure|Fatal"`，不要把整个日志读进上下文；
- MCP 自身的日志在 `LogModelContextProtocol` 分类下。

## 7. 大仓库与版本控制

- **上下文**：每个大模块（`Source/MyGame/Combat/` 等）放一个 `AGENTS.md`，写这个模块的约定和禁区；
- **Perforce**：文件默认只读，Agent 编辑会失败。可以加 `PreToolUse` Hook 在编辑前自动 `p4 edit`；Claude Code 也提供 `WorktreeCreate` / `WorktreeRemove` Hook 支持非 git 的版本控制；
- **并行**：每个工作副本都要编译一遍 C++ 并构建 DDC（派生数据缓存）。共享 DDC（Zen 或云端 DDC）能大幅缓解；纯 C++ 任务适合并行，需要编辑器的任务串行；
- **Sandboxes（5.8）**：在编辑器里做探索性修改的隔离区，适合让 Agent 试错，再挑选要保留的改动。

## 8. 代码质量与评审

- UE 的命名前缀（`A`、`U`、`F`、`E`、`I`、`T`）和反射宏由 UHT 强制检查，**不需要写进 AGENTS.md**（避免“Lint 泄漏”）；
- **需要写进去、或交给评审子 Agent 检查的**是 UE 特有的正确性问题：
  - `UObject` 成员按持有责任选型：强持有使用 GC 可追踪的 `UPROPERTY() TObjectPtr`，观察引用可用 `TWeakObjectPtr` 并检查有效性，软引用用于延迟加载且须另核加载后的持有／释放；不要把全部引用改成强持有；
  - `UObject` 用 `NewObject` / `CreateDefaultSubobject` 创建，不要 `new`；构造函数里不要访问 World；
  - 判空用 `IsValid()`；
  - 网络同步：`Replicated` 属性要在 `GetLifetimeReplicatedProps` 里注册，RPC 要做服务端校验；
  - Tick 默认关掉，需要时再开；热路径不要用 `GetAllActorsOfClass`、动态 `Cast` 循环；
  - 头文件遵循 IWYU，前向声明优先，避免让编译时间膨胀。
- 模板里的 [`ue-code-reviewer`](templates/.claude/agents/ue-code-reviewer.md) 子 Agent 按以上清单评审。

### 8.1 离线判定「可走 Live Coding」还是「必须关编辑器全量 UBT」的静态检查器

**Agent 在大型 UE 5.8 仓库里最昂贵的误操作，是在改了 `.h` 头文件里的 `UPROPERTY` / `UFUNCTION` / 虚函数表布局或 `.Build.cs` 模块依赖后仍然直接调 Live Coding，导致热补丁内存错位崩溃，或者把 `.generated.h` 插在别的 `#include` 前面引发整串 UHT 报错。**

```mermaid
flowchart TD
    A["Agent 完成 C++ 代码修改"] --> B["运行 check_ue_diff_gate.py 扫描 git diff"]
    B --> C{"触碰 .Build.cs / .uproject 或反射头文件布局?"}
    C -- "否: 仅改 .cpp 函数体实现" --> D["编辑器开启时调 LiveCoding 编译验证"]
    C -- "是: 含 UPROPERTY/UFUNCTION/类成员变动" --> E["禁止 Live Coding! 关闭编辑器执行完整 UBT 构建"]
    D --> F["运行 Automation Spec 并校验 index.json total > 0"]
    E --> F
```

在触发编译前自动路由并拦截 `.Build.cs` 模块环与 `.generated.h` 顺序错误的零依赖脚本（`scripts/check_ue_diff_gate.py`）：

```python
#!/usr/bin/env python3
"""UE 5.8 编译前静态路由门禁：校验 .generated.h 末尾约束、.Build.cs 依赖环与 Live Coding 安全性。"""
import json
from pathlib import Path
import re
import subprocess
import sys

REFLECTION_MACRO_RE = re.compile(r"\b(UCLASS|USTRUCT|UENUM|UPROPERTY|UFUNCTION|GENERATED_BODY)\b")
INCLUDE_RE = re.compile(r'^\s*#\s*include\s+["<]([^">]+)[">]', re.M)
DEP_MODULE_RE = re.compile(r'(?:Public|Private)DependencyModuleNames\.(?:AddRange|Add)\s*\((.*?)\);', re.S)


def check_generated_header_last(header_path: Path) -> list[str]:
    txt = header_path.read_text(encoding="utf-8", errors="ignore")
    includes = INCLUDE_RE.findall(txt)
    gen_incs = [inc for inc in includes if inc.endswith(".generated.h")]
    if not gen_incs:
        return []
    if len(gen_incs) > 1 or includes[-1] != gen_incs[0]:
        return [f"{header_path}: '{gen_incs[0]}' MUST be the final #include in the header (found '{includes[-1]}' after it)"]
    return []


def check_build_cs_cycles(source_root: Path) -> list[str]:
    graph: dict[str, list[str]] = {}
    for bcs in sorted(source_root.rglob("*.Build.cs")):
        mod_name = bcs.name[: -len(".Build.cs")]
        txt = bcs.read_text(encoding="utf-8", errors="ignore")
        deps = []
        for block in DEP_MODULE_RE.findall(txt):
            deps.extend(re.findall(r'"([A-Za-z0-9_]+)"', block))
        graph[mod_name] = deps

    errors, visiting, visited = [], set(), set()

    def dfs(m: str):
        visiting.add(m)
        for d in graph.get(m, ()):
            if d in graph:
                if d in visiting:
                    errors.append(f"Module dependency cycle in .Build.cs: {m} -> {d}")
                elif d not in visited:
                    dfs(d)
        visiting.remove(m)
        visited.add(m)

    for mod in graph:
        if mod not in visited:
            dfs(mod)
    return errors


def classify_compile_route(repo_root: Path) -> dict:
    changed = subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=repo_root, text=True).splitlines()
    errors = []
    src_dir = repo_root / "Source"
    if src_dir.is_dir():
        errors.extend(check_build_cs_cycles(src_dir))

    requires_full_ubt = False
    reasons = []
    for rel in changed:
        p = repo_root / rel
        if rel.endswith((".Build.cs", ".Target.cs", ".uproject", ".uplugin")):
            requires_full_ubt = True
            reasons.append(f"{rel}: build/module manifest changed")
        elif rel.endswith((".h", ".hpp")) and p.is_file():
            errors.extend(check_generated_header_last(p))
            requires_full_ubt = True
            if REFLECTION_MACRO_RE.search(p.read_text(encoding="utf-8", errors="ignore")):
                reasons.append(f"{rel}: reflected UHT header modified")
            else:
                reasons.append(f"{rel}: C++ header layout modified")

    return {
        "compile_route": "FULL_UBT_REBUILD" if requires_full_ubt else "LIVE_CODING_ELIGIBLE",
        "reasons": reasons,
        "errors": errors,
    }


if __name__ == "__main__":
    res = classify_compile_route(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("."))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(1 if res["errors"] else 0)
```

## 9. 哪些任务适合交给 AI

| 很适合 ✅ | 需要人盯 ⚠️ | 不建议 ❌ |
|---|---|---|
| 纯 C++ 游戏逻辑、数据结构、工具类 | 跨模块重构、改公共头文件（编译影响面大） | 手工“编辑” `.uasset` / `.umap` |
| 编辑器工具、Editor Python 批处理、MCP 工具集 | GAS、网络同步 | 改引擎源码（除非这就是任务本身） |
| Automation Spec 测试 | 渲染、材质、Niagara 的性能调优（要有 Insights 数据） | 平台认证、商店配置 |
| DataTable 数据的批量生成和校验 | 蓝图逻辑修改（先核对工具 schema、回读及编译，再评审相关行为） | 没有测试的战斗手感调参 |
| 日志、崩溃堆栈分析 | 动画蓝图、Control Rig | 美术风格一致性 |

## 10. 推荐的单次任务流程

以下是需要探索与计划的较复杂任务示例；小改动按已有上下文直接推进，不要求重新开会话或重复审批。

```
1. 先复用相关上下文；切换无关任务时再考虑 /clear 或开新会话
2. “阅读 Source/MyGame/Combat，说明数据流和涉及的蓝图类，不要改代码”   ← 探索
3. Plan 模式：说明需求、验收标准、要改哪些头文件                       ← 计划
4. 核对已有授权；涉及头文件或反射宏 → 计划包含“关编辑器 + 完整编译”；缺少决定或授权时请人确认
5. 实现：只改 .cpp → MCP Live Coding；改了头文件 → /ue-build            ← 实现
6. /ue-run-tests MyGame.Combat                                           ← 验证
7. PIE 或打包版试玩（测试工具集 + 人工试玩手感）                         ← 验收
8. 用户要求或具体生命周期／资产／接口风险需要时，用 ue-code-reviewer 独立评审；完成适用验证后提交
```
