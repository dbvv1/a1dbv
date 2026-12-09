# 游戏开发 / Unreal Engine

> 上级目录：[游戏开发分支](../README.md)。本目录单列 UE 的资产、编译与运行入口；引擎选择见 [01 第 3 节](../01-engine-integration.md#3-引擎选择对-ai-coding-的影响)。前置阅读：[07 工作流](../../../docs/07-workflows.md)（验证闭环）和 [03 上下文工程](../../../docs/03-context-engineering.md)。

<a id="一页纸推荐2026-10"></a>

## 一页纸推荐（2026-12）

**先沿用当前项目的构建、测试和编辑器入口；只补确实缺少的操作能力。**

| 当前需要 | 起点与增加条件 |
|---|---|
| C++ 代码修改 | 已有 UBT／自动化测试与源码检索；不为纯代码先启用 MCP 或安装插件 |
| UE 5.8.1+ 的编辑器资产操作 | 已配置的 Editor 脚本或接口优先；缺入口时再评估实验性 Unreal MCP，只启用所需工具集，不默认 All Toolsets |
| UE 5.5–5.7 编辑器操作 | 沿用兼容 Editor Python 或既有入口；确有缺口再评估社区桥，按项目版本核能力 |
| 符号定位、重复构建或评审遗漏 | 需要时再选 Rider／clangd 或模板中的对应检查，不把整套 Skill／Hook／reviewer 当前置 |

选择边界与版本前提见 [01 工具链](01-toolchain.md)和[模板说明](templates/README.md)；没有安全入口时说明缺口，不直接改二进制资产或扩大全部工具权限。

## 四个最重要的认识

1. **保留现有 C++／蓝图分工，按任务核对读改和验证入口。** 二进制格式不等于接入工具后蓝图仍不可见；先确认工具 schema、状态回读和蓝图编译能力，缺必要入口时收窄自动修改范围，不默认迁成 C++。依据与局限见 [03 蓝图与 C++ 的分工](03-engine-fundamentals.md#6-蓝图与-c-的分工)（2026-10-14 核实）。
2. **编译策略与工具发现分开。** 普通实现改动可用已验证的 Live Coding；反射／布局变化优先完整构建与重启作为保守策略，不宣称 Reinstancing 一概不支持。新增 MCP C++ 工具的 `UFUNCTION` 仍按其官方发现契约完整重启，见 [编译与重复运行边界](02-large-project-guide.md#3-编译验证)。
3. **先核目标版本的引擎头文件与编译诊断。** 用项目实际安装版本的声明核对生成代码，不把模型记忆或其他版本的 API 示例直接当作当前契约。
4. **打包版缺少必要观察或动作入口时，再评估窄 MCP 工具。** 开发／测试版可通过 `AddTool()` 显式注册工具，编辑器工具集不会自动发现；服务器无认证，不对本机外开放，也不随正式发行版启用（[官方运行时与安全边界](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor)）。调用成功不等于真实输入或体验验收通过；已有入口足够就不增加 MCP（见 [02 验证与试玩](../02-verification-and-playtesting.md)）。

**依据**：Epic 官方 Unreal MCP 文档与 Skill 契约（一手），采用与撤回判断为本仓经验。

## 和 Unity 分支的对照

| | Unity（[unity/](../unity/README.md)） | Unreal（本目录） |
|---|---|---|
| 官方 Agent 接入 | 缺实时入口时评估 CLI／Pipeline；CLI／MCP 按客户端能力选择，Skill 按知识缺口添加 | 缺实时入口时评估 5.8.1+ 实验性 MCP 与所需工具集，Skill 按知识缺口添加 |
| 资产格式 | 默认经 Editor API；文本修改只作项目已验证的受限例外，保留 GUID／fileID 并核引用 | .uasset／.umap 经 Editor API 修改，不做文本补丁 |
| 编译反馈 | 沿用已有编译入口；CLI 已配置时可用 recompile，不承诺固定时长 | 普通实现改动优先 Live Coding；反射／布局变化默认完整构建重启，详见上文编译边界 |
| 测试 | 先用已有入口；`unity test` 区分 8／6 并核报告与范围，异步 Editor 测试另取终态 | 命令行自动化测试＋结果报告；核实际执行范围，不以退出成功代替验收 |
| 运行时验证 | 帧持续推进＋Console／截图／任务断言 | PIE 状态＋任务断言；打包版缺观测时再评估窄 MCP 工具 |
| 隔离试错 | 沿用项目版本控制与恢复点 | 同样保留版本控制与恢复点；5.8 Sandboxes 可补充编辑器内容试错，不替代代码与资产历史（[官方版本控制说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/collaboration-and-version-control-in-unreal-engine)） |

## 文档索引

| 文档 | 内容 |
|---|---|
| [01-toolchain.md](01-toolchain.md) | UE 5.8 官方 MCP（架构、配置、写自己的工具、**打包版也能跑 MCP**）、Epic 的 Claude Code 插件、5.8 中和 AI 相关的功能、UEFN 的 AI 功能、社区方案、IDE |
| [02-large-project-guide.md](02-large-project-guide.md) | 大型项目落地：二进制资产与禁区、Live Coding 和 UBT 两档编译、命令行自动化测试、PIE 和打包版的试玩验证、Perforce、评审清单 |
| [**03-engine-fundamentals.md**](03-engine-fundamentals.md) | **Unreal 基础知识**：对象模型、Gameplay Framework、反射与 UHT、GC、模块与构建、蓝图与 C++ 分工、常用系统（Subsystem、Enhanced Input、GAS、StateTree）、网络同步、资产管理、World Partition 与渲染、测试调试、版本路线；每节附“AI 要点” |
| [04-animation-and-locomotion.md](04-animation-and-locomotion.md) | **角色动画与运动运行时（5.8）**：`NativeUpdateAnimation`／`NativeThreadSafeUpdateAnimation` 双阶段快照 C++ 实现、GASP 5.8 `UChooserTable + Pose Search + BlendStack`、`MotionWarping` 防拉扯与骨骼/Montage 无头 `AutomationTest` |
| [05-pcg-and-content-authoring.md](05-pcg-and-content-authoring.md) | **内容作者工具与 PCG（5.8）**：`UPrimaryDataAsset::IsDataValid` C++ 强校验、PCG 程序化上层无损手动覆盖契约、PVE（Nanite 植被）边界与 `UnrealEditor-Cmd` Python 批量数据门禁 |
| [06-chaos-physics-and-interaction.md](06-chaos-physics-and-interaction.md) | **Chaos 物理交互与机关**：碰撞通道宏与 Profile `AutomationTest` 锁定、`UPhysicsHandleComponent` 单一写者防穿墙/防“踩箱升天”、`AsyncPhysicsTickActor` 线程隔离与 `UPhysicalMaterial` 解耦 |
| [07-lumen-megalights-and-lighting.md](07-lumen-megalights-and-lighting.md) | **场景渲染与光照（5.8）**：Lumen 60fps CVar 分档表、正式版 `MegaLights` 衰减包围盒无头巡检、锁死手动曝光标尺与固定机位截图＋`CsvProfile` GPU P95 回归门禁 |
| [templates/](templates/README.md) | 可以拷进 UE 项目的配置：AGENTS.md、CLAUDE.md、保护 Hook、`ue-build` / `ue-run-tests` Skill、`ue-code-reviewer` 子 Agent |

### 跨模块 UE 5.8 专题导航

以下 UE 专属实现、架构选型与资产管线分布在跨引擎专题中，可直接按任务跳转：

| 任务场景 | 对应章节与 UE 重点 |
|---|---|
| **3D 角色控制与移动扩展** | [04 角色运动 · UE CharacterMovement](../04-client-modules.md#unreal先扩展-charactermovement不搬-unity-的-motor-调度)：扩展 `UCharacterMovementComponent` 而非照搬 Unity Motor 调度，兼顾根运动与网络移动 |
| **AI 感知、状态机与 StateTree** | [05 状态机与行为树](../05-gameplay-architecture.md#3-状态机与行为树先定义打断关系)：定义打断优先级、区分 AI Perception 刺激过期与记忆遗忘、按复杂度选局部状态机或 StateTree |
| **战斗结算与 GAS 取舍** | [05 战斗与技能](../05-gameplay-architecture.md#7-战斗与技能先统一结算再决定-gas)：先统一命中／资源结算所有权，再评估是否引入 Gameplay Ability System |
| **相机职责边界与可读性** | [05 Unreal 相机职责边界](../05-gameplay-architecture.md#unreal同样的可读性目标不同的职责边界)：`PlayerCameraManager`、SpringArm 碰撞与瞄准视差约束 |
| **存档、输入、UI、性能与发布** | [04 客户端模块任务入口](../04-client-modules.md#3-按当前任务选择实现与验收)：`USaveGame` 槽位迁移、Enhanced Input、CommonUI／Viewmodel、Unreal Insights 与 PSO 预热 |
| **联网同步、房间与权威结算** | [07 现成引擎栈联机起点](../07-networking-and-server.md#3-在现成引擎栈中从哪里开始)：Replication 与预测边界、托管会话接入、云档版本冲突处理 |
| **3D、材质特效与音频供给** | [03 资产管线总览](../03-generative-ai-in-games.md#1-资产管线agent-负责搬运和规范) · [材质与 Niagara 参数暴露](../assets/materials.md#特效把玩法时间留在运行时) · [MetaSound 与混音总线](../assets/audio.md#先让声音成为好玩的反馈再增加素材数量) |
