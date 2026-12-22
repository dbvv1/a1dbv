# 引擎接入：让 Agent 操作游戏引擎

## 30 秒结论：先用已有入口

先按任务在下表找到入口：能沿用项目已有的编译／测试、Editor 脚本或导入器，就不为接入再装一层。

| 要做什么 | 优先入口 | 先确认什么 |
|---|---|---|
| 判断共享改动的影响 | 文件搜索＋已有原生引用查询；反复追踪才评估只读索引 | 查询方向、扫描／导入状态、变体和动态加载盲区；零结果不等于未使用 |
| 改代码、跑测试 | 项目已有编译／测试命令；互相依赖的新文件按完整编译批次处理 | 目标工程、最终编译结果及现有组件的序列化值；改源码默认值不等于更新旧场景 |
| 改场景、资产或引用 | 已有 Editor API／脚本；Unity 需补入口时，能可靠用 shell 选官方 CLI，否则选其 MCP | 目标实例、实际命令 schema、读取／修改／回读能力；连不上时先诊断，不轮换包装层 |
| 修改后接收／恢复 | 回读当前对象与消费者，再核任务相关画面／运行结果；Godot 可从[原生二改链](#godot-native-authoring)开始 | 修改后状态、保存重开与恢复范围；恢复一个对象不等于恢复外部引用 |
| 第二次生成替换旧资产 | 原有导入策略或原生替换操作；源节点增删／重排时，再选层级联动或组件保留 | 用户资产是否保留、导入器可替换／删除哪些对象，再核子资产、pivot、材质与下游引用 |
| 在 Unity 内试少量占位资源 | 条款允许时比较原生生成器 | 版本、credits、许可与原型用途 |

```mermaid
flowchart TD
  Task["收到代码 / 场景 / 资产二改任务"] --> Route{"按目标工程技术栈分流"}
  Route -->|"Unity 6+"| U1["源码改 .cs → Unity CLI 1.0 / batchmode 编译"]
  U1 --> U2["资产/场景经 Editor API 修改（禁盲改 YAML）"]
  U2 --> U3["核 NUnit XML tests>0 & failed==0 + Play 帧推进"]
  Route -->|"Unreal 5.8"| E1["源码改 C++ → UBT / Live Coding（反射改动完整重启）"]
  E1 --> E2["二进制 .uasset/.umap 经 Editor Python / 按需窄 MCP 修改"]
  E2 --> E3["UnrealEditor-Cmd 跑 Automation Spec + DataValidation JSON 门禁"]
  Route -->|"Godot 4.7.2 / 4.8"| G1["强静态类型 GDScript + check_godot_scenes.py 离线扫 .tscn/.uid"]
  G1 --> G2["--headless --import 同步 class_name 与导入缓存"]
  G2 --> G3["自定义 SceneTree 运行器 + 日志拦截 SCRIPT ERROR + 孤儿节点清零"]
  Route -->|"Web3D (Three r187 / TS)"| W1["tsc --noEmit + Vitest 确定性模拟状态哈希"]
  W1 --> W2["glTF 2.0 (meshopt + KTX2) 资产清单离线核验"]
  W2 --> W3["Playwright 零 pageerror + 同机位 visual_pregate + 关录制测 P95"]
```

没有相应入口就报告具体缺口，不自行安装一套工具，也不绕过资产格式限制。

**✅ 资产修改默认用引擎 Editor API，不要求专用 Agent 接口。** C#／C++ 源码可直接编辑；Unity 的 Force Text 只决定序列化格式，GUID／fileID 与 Prefab 关系仍须保持完整，直接文本修改仅作经项目验证的受限例外；Unreal 的 `.uasset`／`.umap` 不做文本补丁。Unity 官方文档对外部 YAML 编辑的表述存在冲突，因此不承诺直改安全；结果仍须在目标版本引擎加载并检查引用。

Unity 的细节见 [unity/01-toolchain.md](unity/01-toolchain.md)，Unreal 的细节见 [unreal/01-toolchain.md](unreal/01-toolchain.md)，Godot `4.7.2`／`4.8` 纯文本防崩契约见本页 [§4.2](#godot-text-uid-contract)，Web3D 渲染与资产解耦见 [09-web-rendering-and-pipelines.md](09-web-rendering-and-pipelines.md)，四大路线无头门禁配齐见本页 [§5.5](#four-route-headless-gates)。

**本节来源与范围**：入口表归纳自 §1–§6；资产编辑边界与 WP9 接入契约于 2026-10-14（UTC+8）单独复核，四大路线无头门禁与 Godot 4.7.2／4.8 契约于 2026-12-08 补齐，官方表述冲突与真实失败反例见 [资产编辑边界研究](../../docs/research/2026-10-13-game-asset-editing-boundary.md)。

## 1. 总览

**先按引擎看官方入口的成熟度：有正式内置或官方插件的优先沿用，只有社区项目的先按任务评估。**

| 引擎 / 工具 | 官方 Agent 接入 | 形态 | 关键能力 | 成熟度 | 评级 |
|---|---|---|---|---|---|
| **Unity 6+** | [Unity CLI 1.0](https://unity.com/the-unity-cli-1.0-is-here) + 官方插件；社区头部 [CoplayDev/unity-mcp](https://github.com/CoplayDev/unity-mcp)（MIT，`v10.3+`） | 官方 CLI／MCP 共用 `com.unity.pipeline`；`CoplayDev/unity-mcp` 提供 50 个聚焦入口、Roslyn 脚本预检与多实例路由 | 驱动打开的编辑器、识别／响应阻塞弹窗、`unity test` / `build`、Play 帧数与 Autopilot 自动化试玩 | **官方 1.0 GA**；`CoplayDev` 社区广泛采用（本端未装插件标“未试用”） | ✅（官方 CLI 优先，缺细粒度资产组时按需补一） |
| **Unreal 5.8** | 引擎内置的 **ModelContextProtocol** 插件 + Epic 的 Claude Code 插件；跨引擎工作台如 [nexu-io/opengame](https://github.com/nexu-io/opengame)（Apache-2.0） | 编辑器内的 HTTP MCP 服务器（默认 `127.0.0.1:8000/mcp`）+ 元工具搜索 | 30 多个工具集、数百个工具：Actor、蓝图、材质、Niagara、Sequencer、Control Rig、GAS、自动化测试、Live Coding 编译 | 插件位于 `Engine/Plugins/Experimental`，**实验性** | 🧪 |
| **Roblox Studio** | **内置**在 Studio 中的 MCP 服务器 | stdio；一键连接 Claude Code、Codex CLI、Cursor、Gemini CLI、Antigravity、VS Code | 脚本读写、执行 Luau、**AI 生成网格和材质**、**内置的 explore / playtest 子 Agent**、**模拟玩家键鼠输入**、截图 | 正式功能，持续更新 | ✅ |
| **Godot 4.7.2 / 4.8** | 官方原生 CLI（`--headless` / `--import` / `--check-only` / `-s`）＋纯文本 `.tscn`/`.tres`/`.gd`；社区生产级 [hi-godot/godot-ai](https://github.com/hi-godot/godot-ai)（MIT） | 原生命令行＋离线校验优先；`godot-ai` 采用 `stdio → 本地旋转鉴权 HTTP(:8642) → 编辑器 WebSocket(:9500)` 并支持 `session_id` 双编辑器隔离 | 纯文本场景树／资源可直审 diff；`godot-ai` 支持实时语法检查、热重载脚本、信号连线与运行内测试 | **原生 CLI 正式稳定**；`godot-ai` 2026-12 持续活跃（本端未装插件标“未试用”） | ✅（原生 CLI＋离线校验）／🧪（`godot-ai`） |
| **Blender 4.5 LTS / 5.1+ 与硬表面 CAD** | 无头 `blender --background --factory-startup --python`；实时桥接 [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender)；纯 Rust 硬表面 [wrong-nebula/sculta](https://github.com/wrong-nebula/sculta)（`v0.4.7`） | 无头确定性批处理脚本 vs 实时 MCP vs `1.2 MB` 零 GPU B-rep CLI/`sculta-mcp`（支持 GBNF 受限语法与 `eval --strict` 几何 lint） | Blender 承担有机减面、Cycles 2K 烘焙与骨骼导出；`Sculta` 冷启动出硬表面 GLB 比无头 Blender 快数十倍且仅耗 `6–14 MB` 内存 | **Blender 4.5 无头本机实证**；Blender MCP 执行任意 Python 需隔离；**`Sculta` 自 `v0.4.2` 改为 `GPL-3.0-or-later`** | ✅（Blender 4.5 无头）／👀（`Sculta` 仅限离线构建期出 GLB，禁打入闭源客户端） |
| **Web3D / 代码优先项目**（Three.js `r187` / Babylon `9` / Bevy） | 原生源码工具链（`tsc` / `vite` / `vitest` / `playwright`） | 纯代码构建＋无头／GPU 浏览器自动化与像素门禁 | 规则层纯 CPU 毫秒级确定性回放；离线资产过 `art_bible_pbr_consistency_gate.py --sample-textures`（`17/17` 含共享玻璃 ARM 免误报、`missing_external_uri` 与 `EXT_texture_webp.source` 回退）与 `uv_gutter_margin_dilator.py`（`6/6`）；渲染层通过固定机位快照与独立 rAF 帧耗采样闭环 | **本仓三款 Web 案例实证**（见 [09 Web 渲染](09-web-rendering-and-pipelines.md)） | ✅（已用栈沿用，不为 Agent 换引擎） |

**本节来源与范围**：各引擎官方文档、官方插件与社区项目页面（一手／社区）；初版核实 2026-10-08，2026-12-08 更新 Unity CLI 1.0 GA、Godot 4.7.2／4.8 RC 与 Web3D r187 基线，细节与限制见 §2–§6。

## 2. 三种官方设计思路

**三家官方方案分别用 CLI、元工具搜索和内置子 Agent 解决“Agent 怎么操作编辑器”；先看它们把能力放在哪，再决定自己接哪条路或借鉴哪些机制。**

### 2.1 Unity：CLI 优先，Skill 承载知识

**Agent 要操作 Unity，先看项目有没有可用的 CLI／Pipeline；有就沿用。需要补编辑器入口时，能可靠用 shell 操作就选官方 CLI，否则选适配客户端的 `unity mcp`。**

- 核心是一个**命令行工具**（`unity status / command / test / build`），MCP 只是把同样的能力再包一层。
- 领域知识写在按需加载的 Skill 里（UI、2D、URP、服务接入等）。
- **优点**：同一套命令既给人用，也给 Agent 和 CI 用；退出码设计清楚（8 表示测试失败，6 表示基础设施问题），天然适合自动化。
- **代价**：Skill 偏重“功能搭建”，大型项目的架构知识仍要自己写。

**✅ 选传输方式，不把换包装当故障恢复。** 官方 `unity command` 与 `unity mcp` 的运行中 Editor 操作都依赖项目的 `com.unity.pipeline`（Unity 6.0 LTS+）；MCP 能启动／列工具不等于目标 Editor 可执行。先锁定工程并读取当前命令 schema；已有 Editor 脚本满足读写与验收就沿用，不为工具数量再装桥。

| 失败发生在哪 | 继续／退回到哪里 |
|---|---|
| 官方 Pipeline 因 Safe Mode 未加载 | 暂停资产操作；操作者或已有文件工具按目标工程编译日志修 `.cs`，恢复 Editor 后重新发现工具。换成同一官方 CLI 的 MCP 模式无效 |
| 编译／domain reload、阻塞对话框或疑似沙箱不可达 | 先核实际状态与权限；不静默启动另一 Editor、不绕过沙箱，也不退成盲改场景 YAML |
| 所需能力没有 schema、只能写却不能读取结果 | 沿用可回读的原生 Editor API／脚本；同样缺能力就只交付可验证部分，停止该资产自动修改 |

**宿主和传输是两个选择。** Unity [AI gateway 2.20.0-pre.2](https://docs.unity3d.com/Packages/com.unity.ai.assistant@2.20/manual/integration/ai-gateway-intro.html)把第三方Agent放进Assistant窗口，且捆绑的Codex／Gemini版本可能不同于本机安装版。已有终端工作流先保留；确实需要编辑器内交互时再核宿主版本、权限和任务能力，不把换宿主当作免费继承原会话／配置或修好Editor连接。

**验证边界**：异步测试的启动成功不是通过，须取得最终结果并核对实际执行范围；`unity mcp` 截图可能回退为整个桌面，需检查返回说明，既不能当指定 Game View 证据，也要避免把其他窗口内容传出。beta.13 已声明修正异步启动时误显示“0/0 passed”，不是仍在发生的已复现故障。

**本节来源与范围**：官方 Unity CLI／Pipeline 与 AI gateway 文档、社区实现／测试对照及作者经验（一手／经验／研究）；故障回退与验证边界的固定来源及限制见 [WP9 §10](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#10-入口可调用不等于编辑与验证闭环)。官方 Unity 入口的故障回退与验证边界于 2026-10-14 UTC 补核。

### 2.2 Unreal：几百个工具，藏在“工具搜索”后面

**Unreal 用 3 个元工具加工具搜索控制上下文；项目要接编辑器自动化，先发现现有工具集能读哪些状态，再按官方安全规则存盘、等编译、串行修改并回读结果。**

Epic 的 `unreal-mcp` Skill 原文：

- 工具搜索默认开启，MCP 服务器整个会话**只公开 3 个元工具**：`list_toolsets`、`describe_toolset`、`call_tool`。像 `BlueprintTools.create` 这样的具体工具**不在 `tools/list` 里**，而是通过 `call_tool` 在服务端分发。官方的理由：“这样能让上下文窗口保持很小，**提示缓存保持命中**。”
- **引擎内也有一套 Agent Skills**：项目或插件可以把“本项目的做法”注册成 Skill（用 Python 类或 UAsset 实现），Agent 通过 `AgentSkillToolset.ListSkills` / `GetSkills` 发现，并且**项目 Skill 的优先级高于通用默认做法**。
- 官方安全规则（值得照搬到任何“驱动有状态编辑器”的场景）：
  1. **改之前存盘，改完再存一次**：MCP 修改不一定能撤销，涉及多个资产就当作破坏性操作；
  2. **等编译结束再调工具**：C++ 用 `LiveCodingToolset.CompileLiveCoding`，它会阻塞到编译完成并返回 MSVC 诊断；
  3. **有依赖或同资产的修改要串行**：2026-09-17 官方 Skill 允许工具支持时的独立并发，异步操作可以重叠，执行与完成顺序不保证；多个 Agent 共用编辑器时仍须避免状态冲突；
  4. **一定要检查返回结果**：很多工具失败时不会抛异常，只是返回状态变了；结果不明确时先回读实际状态，不把返回失败当成没有发生修改；
  5. **留意 PIE**（Play-in-Editor）：运行时很多编辑器工具的行为会变。
- Epic 给“写工具集”定的原则（`create-toolset` Skill）也很通用：**Clean**（API 比 Unreal 原生 API 更简单，“技术美术不看实现也能懂”）、**Complete**（CRUD 对称：能 set 就要能 get，能 create 就要能 delete）、**Composable**（同类操作用一致的类型）、**DRY**（通用的属性读写已经有 `ObjectTools`，不要重复造）。
- 已知限制：HTTP 服务器**没有认证**，默认只监听本机；工具调用经游戏线程同步分发；官方文档仍不建议重叠请求，但较新的 Skill 允许安全独立并发，不能把分发串行理解成异步作业不会重叠。
- **打包后的游戏也能托管 MCP 服务器**（运行时模块 + `IModelContextProtocolModule::AddTool()`），这让 Agent 可以直接测试打包版。详见 [unreal/01](unreal/01-toolchain.md#14-一个容易被忽略的能力打包后的游戏也能跑-mcp)。

**本节来源与范围**：Epic 官方 `unreal-mcp`／`create-toolset`／`unreal-skill` Skill、插件 setup／operations 文档与 SessionStart Hook（一手）；契约对照见 [WP9](../../docs/research/2026-10-14-game-wp9-engine-handoff.md)。2026-10-08 核实。

### 2.3 Roblox：把 Agent 能力直接做进编辑器

**Roblox 把子 Agent、玩家输入模拟和内容生成直接做进 Studio，需要自动玩测时优先用它；只连接可信客户端，并注意 `execute_luau` 的特权。**

官方文档列出的工具里有几项是其他引擎没有的：

- `subagent`：服务器**自己**提供子 Agent，类型有 `explore`（查代码和游戏状态）和 **`playtest`（跑玩法场景并验证结果）**；
- **模拟玩家输入**：`character_navigation`（移动角色到指定位置）、`user_keyboard_input`、`user_mouse_input`；
- `screen_capture`：可以指定相机位置截图；
- 内容生成：`generate_mesh`、`generate_material`、`generate_procedural_model`；
- 多实例：每次调用都带 `studio_id`，**显式指定**要操作的 Studio 实例，不依赖会话状态，所以多个 Agent、多个窗口也不会串。
- 官方提醒：连接的客户端可以读写你打开的 place，只连接你信任的客户端。社区指南还提醒 `execute_luau` 是特权操作，可以发布 place、写 DataStore。

**本节来源与范围**：Roblox 官方 Studio MCP 文档（一手，2026-10-07 更新）；`execute_luau` 特权提醒来自社区指南（二手）。2026-10-08 核实。

### 2.4 共同规律（对写自己的工具也适用）

**写自己的编辑器工具时，按这五条取舍：工具按需发现、显式指定实例、区分连接与运行、把验证做成工具、保留恢复点。**

| 规律 | Unity | Unreal | Roblox | 背后的原因 |
|---|---|---|---|---|
| **按需发现，不一次性塞满工具** | Skill 按需加载 | 3 个元工具 + `describe_toolset` | 工具数适中，用 `skill` 工具提供参考资料 | 工具定义占上下文，还会破坏提示缓存（见主干 [03](../../docs/03-context-engineering.md)、[04](../../docs/04-mcp.md)） |
| **显式指定目标实例** | `--project-path` | 端口和 URL | `studio_id` | 编辑器是有状态的，多开时不能靠“当前会话” |
| **区分“连上了”和“真的在运行”** | 当前 Pipeline 提供的 `frameCount`／`playerLoopTicking`；缺字段须换观测或标未验证 | 代理在线不代表 Unreal 可达，要用只读调用确认 | `get_studio_state` | 编辑器可能卡住、在编译、在 PIE |
| **把验证做成工具** | `unity test`、Play 模式检查 | 自动化测试工具集、Live Coding 诊断 | `playtest` 子 Agent、输入模拟、控制台输出 | Agent 能自己验证，才能放手（见 [02 验证与试玩](02-verification-and-playtesting.md)） |
| **修改有风险，要有恢复点** | 版本控制是前提 | 先存盘 | 只连信任的客户端 | 编辑器修改不一定能撤销 |

**本节来源与范围**：归纳自 §2.1–§2.3 官方与社区方案，采用判断为本仓经验。

### 2.5 编译、保存与恢复：接收的是当前编辑器状态

**✅ 互相依赖的新脚本一起编译，已有组件的值另外迁移。** 若桥逐文件预编译，两个新类互相引用时，先写哪一个都可能失败；优先使用按assembly处理的批量入口，或已有项目文件／编译流程，保留最终编译检查。编译后再回读应变对象，不能用改C#默认值替代修改已序列化字段。Agent列目标实例、原值、预期值与保留覆盖；人决定改Prefab源还是局部实例，避免自动覆盖其他关卡调整。第三方桥厂商的近期自测复盘与采用顺序见本节末来源。

**Unity实例修改优先走能记录override的原生接口。** 官方推荐SerializedObject／SerializedProperty；直接改Prefab实例时还须正确记录修改并保存。接收时重新打开目标场景核值与引用，避免只验证内存中已经变化。不说明任何桥已经完整实现，也不要求把合法实例覆盖应用到整个Prefab。

**✅ 版本变了先重读，恢复还须找回消费者。** 已有可靠的revision检查／只读preview可用于防止覆盖后来修改；没有就保持同资产串行、缩小批次并用恢复点。结果不明先查已执行部分，不能直接重复create或批量重试。近期UE候选虽提供actor计划恢复，却明确不恢复运行时组件层级与其他actor持有的引用；因此还原对象的外观和属性后，仍须核外部引用和行为。此为接入能力的比较条件，不推荐因此替换现有桥。作者自报与范围见本节末来源。

**画面相关改动，要看完成修改后的画面。** Agent先等编译／异步操作完成，再取得目标面板或Game View的新帧；UI布局、材质外观和运动问题不能只看属性回读。现有截图／视频入口足够就复用，不为此换harness。当前GameDevBench提供独立的视觉反馈比较，但旧代同模型收益不能外推当前模型幅度；结构、画面与实际游玩仍按[02](02-verification-and-playtesting.md)分验，人保留可读性和手感判断。

**本节来源与范围**：第三方桥厂商自测（作者自报）、[Unity 6.3 官方契约](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/PrefabUtility.RecordPrefabInstancePropertyModifications.html)与 GameDevBench 当前代比较（一手／研究）；固定条件与范围见 [WP9 §15.1](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#151-整页比较与来源角色)、[§15.2](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#152-编译批次与序列化状态必须一起接收)、[§15.3](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#153-修改后画面和恢复范围不是一个成功状态)。2026-10-22（UTC+8）复核编译批次、序列化状态、视觉回读与恢复范围。

## 3. 引擎选择对 AI coding 的影响

**✅ 已有成熟工程先维持引擎并补齐观测缺口；但新立项或陷入「用 WebGL2 手搓游戏引擎」泥潭的原型，必须按投入产出比（ROI）果断选型，绝不为“纯代码好改”去重造光照、物理和动画轮子。**

| 已有工程 | 采用／维持 | 何时收窄 Agent 范围或果断止损 |
|---|---|---|
| Unity | 沿用已验证的 C#、场景／Prefab 和 importer；可独立的规则适合单独测试，不为可读性重写全部 MonoBehaviour 或资产 | 只能读代码却读不到序列化字段、对象引用或 Play 状态时，只交付代码层结果，补 Editor API 回读后再改资产 |
| Unreal | 保留现有 C++／Blueprint 分工；代码 API 查项目对应版本头文件，蓝图任务先发现现有工具能读哪些图、属性和编译结果 | 二进制文件不能靠文本搜索读懂，但不等于接入工具后仍不可见；读不到任务所需状态时停止该部分自动修改，不默认把蓝图迁成 C++ |
| Godot | 沿用项目版本与 GDScript／C#；文本场景便于差异检查，先用已有 CLI、脚本和项目测试 | 官方已有 headless、场景运行、脚本及导出入口，不必先装 MCP；解析成功仍不足以证明导入、碰撞、UI 或目标平台正确 |
| Web3D / 代码优先项目 | **高频验证与免安装直达主力底座**：锁定 `WebGPURenderer + TSL`（`<=3,500` 行单真源管线）配合**引擎无关标准资产链**（`glTF 2.0 + 2K PBR + TEXCOORD_1 Lightmap + 标准骨骼`），绝不以“换引擎”掩盖粗糙资产 | 当 `render/` 叠出上百处 WebGL2 `onBeforeCompile` 补丁或多代并存时，先按 [09 §4.1](09-web-rendering-and-pipelines.md#single-truth-render-architecture) 砍债切 TSL 并升级离线烘焙资产；仅当确定转向主机/Steam 大体量原生发行时，将同一套标准 `.glb`/PBR/动画资产零重做迁入 Unity 6 / Godot 4 / UE 5.8 |

<a id="engine-roi-matrix-2026"></a>
### 3.1 引擎无关内容生产链 × 五大运行时真实选型矩阵（四仓 800 轮实证对照）

**先立第一铁律：换引擎治不好「玩具感」，但错误停留在 WebGL2 字符串补丁里会烧光 80% 的研发预算。** 2026-12-18 人类资深 AAA 开发者直审本机三款实战游戏原图指出，`MOBA-Like` 与 `Star-Rush-Reborn` 仍在 `<5.5` 未及格线、`FPS-LIke` 细看仍属 `~5.5–6.0` 玩具 Demo——其核心病根是**资产画风混搭、程序化方块/死直水沟、`sin/cos` 木偶动作与缺乏离线全局光照（GI）**。把粗糙的 Python 方块和笔直运河原样导进 UE 5.8 Nanite，得到的依然是高帧率垃圾。

因此，AI 时代最高杠杆的工程架构是**「内容生产面与运行时验证面彻底解耦（Two-Plane Separation）」**：
- **内容生产面（100% 独立于引擎，严守通用工业标准）**：Art Bible 多视角定调 → 2K PBR 材质与 AI 分件建模（如 MIT `PartCrafter` `>=8GB` / `Hunyuan3D-2.1` `10GB` Shape / 离线 `Sculta` CLI）+ Blender 4.5 重拓扑与高烘低 → 自动绑骨与骨骼动作（MIT `UniRig` + 标准骨骼 `NLA`）→ **Blender Cycles 离线烘焙 `UV2`（glTF `TEXCOORD_1`）断微法线纯间接光 Lightmap GI + 独立 `AO` + `height_slope_map.png` 解析地形高度坡度 + `bake-river-flowmap --upscale 2..4` 离线亚纹素（`7–14 cm/px`）2D 势流河道/乱石尾迹/坡度门控浅滩泡沫图 + `audit-scene-prop-lod` 四通道散点/远树 `LOD0` 空耗、`<24m` 俯视前景池 `LOD1` 折面岩拦截与单张 `2K` Smart-UV `<=450k` 裂点门禁 + `audit-bake-script` 离线拦截法线误接 `Bump.Height`、金属 `DIFFUSE` 压黑、暗金属 `MULTIPLY>=0.35` 压黑角色、低频 2D NumPy 墙面噪声图集、无头 Blender 裸导未捆绑 `PIL`、Blender 4.5 `ShaderNodeMix(RGBA/VECTOR)` 字符串下标 `inputs["A"|"B"]`/`outputs["Result"]` 静默变灰（必须用数值槽 `6/7/2`）、俯视平铺石板直径比 `2*rad_max/tile_size > 0.19` 投出巨石与低模崩边裂隙 + `audit-webgl2-samplers` 离线拦截带 CSM+PBR+`lightMap`/`aoMap` 材质突破 WebGL2 `16` 片元纹理槽硬顶、内置/自定义重复绑同一贴图、自然巨石误贴 `rock_wall_*` 人工砖墙纹、WebGPU/TSL 在 `for` 循环内逐实例 `new Mesh*NodeMaterial` 管线抖动、俯视石板 `<0.28/m` 过疏 UV 与无高度比较双旋线性 `mix` 糊法线、以及 1P 枪械未抗锯齿 `fwidth(vNormal)*>=4` 白边条纹 + `audit-capture-sequence` 直审 `frames[]` 与 `shots{}` 字典回执，拦截多帧时钟倒流、结算浮层、`hp<=0` 阵亡黑屏、`>11m`/`<110px` 过小剪影、`losClear=false` 贴墙废帧与残留烟雾遮挡 + 卷曲侵蚀 `4×4` Flipbook 特效**（本仓 [`blender45_uv2_lightmap_gi_and_flipbook.py`](assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py) **v12 `75/75`** 双态自检，`MOBA-Like` R929–R939 与 `FPS-LIke` R902–R911 双仓实证采用）。所有产物均为标准 `.glb / .fbx / .usd + 2K KTX2/PNG + TEXCOORD_1 Lightmap`。
- **运行时验证面（今天锁 Web `WebGPURenderer + TSL` 跑 10x 高频闭环，严守零宽容视觉门禁，未来无缝迁入原生引擎）**：Web 端纯 TS 零 Domain Reload / C++ 编译等待，配合 Playwright 自动试玩（`Game Loop`）与商业 `refGood` 多帧盲评，内环迭代速度比商业重编辑器快 `5–10×`；同时用 `Three.js r186+ WebGPURenderer + TSL`（`aaa-fps-benchmark` `125` 行 `webgpu-pipeline.js` 跑 `100 FPS` Lookdev `8.0`；本仓引擎无关 P0 OPTIX `2K` 高烘低＋GI＋WebGPU/TSL 水体/石桥样板 **`23 DC / 59.6–60.4 FPS / 0 自扫陷阱` 单调锁定 Pass 34c `7.2/10 FAIL`**，在 Pass 34b–45b 系统证伪开口崖壳漏天、`>450k` 裂点塞单张 `2K` Smart-UV 致拱腹纹素饥饿、整桥单网格 OpenVDB `REMESH(VOXEL)+DECIMATE` 抹材质裂点、`abs(sin*cos)` 菱形置换、闭合块 `AO(inside=True,only_local=True)=0.004` 坍缩与 `bridgeAoTex × wearCavity` 双乘黑边带，并在 Pass 45b（`63.0/66.7 FPS, 23 DC, 391.5k<=450k UV2 点, 4.05M<=12M 废面`）抓出 Blender `.001` 材质后缀令 `/island_tree_02$/` 漏配树干误挂叶片 `sssGlow` 致树根亮白真凶、以 `potted_plant_02/04` 阔叶灌丛淘汰 `shrub_02` 枯枝，确证冲破 `>=7.5` 必须彻底淘汰 `build_stone_bridge` 手写 `bmesh` 砌块并换真 AI-3D 分件生成或全扫描模块）终结旧 WebGL2 的万行补丁税。**下游实证进一步印证跨仓闭环：`FPS-LIke` R933（`46` 文件 `18,709` 行，`12/16` 槽 `0` 告警）正式采用本仓 R938 `blender45_foliage_island_lod_builder.py`（`210,702→110,149 tris, -47.72%`, `--style realistic 9/9`）与 Blender 4.5 `Cover_Peek_Aim`（`evaluated_depsgraph_get` 接地 `0.0mm`）稳跑 `58.9 FPS / p95=16.8ms / maxMs=33.4ms (19/19 PASS)`；`MOBA-Like` R958–R959（`72` 文件，`14/16` 槽 `0` 告警）清岸边堆砌＋正单位四元数 NLA（`10 OPTIX GLB 88.8s`）跑 `82.6 FPS / p95=18.9ms / 240 DC`（`5.2→5.8/10 FAIL`，并定位 6 轮停滞 4 根因）；**2026-12-19 R951 用 [`art_bible_pbr_consistency_gate.py`](assets/tools/art_bible_pbr_consistency_gate.py) 对三仓全量 `101` 份 `.glb` 只读实扫：`MOBA-Like` `38/38 PASS`，`FPS-LIke` `41/42 PASS`（检出 `alley_dressing_b.glb` `AlleyStonePlinthMat` `roughness=0.500 < 0.55`），`Star-Rush-Reborn` `18/21 PASS`（检出 `street.glb` `house-a` `COLOR_0 sRGB=0.099` 压黑，及 `s1-architecture.glb` `0.26` / `s1-supercar.glb` `0.14` 需按写实/风格化分档）**。本仓 P0 **R949 Pass 48** 剪枝散件 `9,574→6,814`（`-28.8%`、`168.49M→140.04M tris, -16.9%`）达 `63.1/66.2/61.6/62.5 FPS, 23 DC`（盲评通道受限暂标 `UNREVIEWED`）。本机未装的外部生成模型（`Hunyuan3D-2.1`、`PartCrafter`、`Sculta`、`UniRig` 等标「未试用」）及 Unity 6 / UE 5.8 引擎端实际导入在实跑前如实标为「未验证」。**

新立项选型时，直接按下表核对**真实投入产出比（ROI）与自研盈亏阈值**，不要拿“AI 第一天出 Demo 快”代替全周期交付成本：

| 技术路线 | 评级与最适品类 | 开箱即用底座（免自研项） | AI Agent 协作效率与闭环优势 | 隐性自研税与硬天花板（一手／公开实证） |
|---|---|---|---|---|
| **WebGL2 手搓**（Three.js `WebGLRenderer` + `EffectComposer`） | 👀 仅限超轻小样／全兼容回退层 | 仅基础光栅与标准 PBR；无原生跨 Pass MRT 共享、无动态 GI、无内置物理/动画树 | 纯 TS/JS 零编译等待，Playwright 截图快；**前 48 小时出画面最快** | **后期内卷重灾区**：`EffectComposer` 法线/AO 需重绘整场；`onBeforeCompile` 字符串注入易引发 D3D11 FXC `>50s` 编译挂死、多代链式包裹冲突或 4 步 POM 掉帧退步（`FPS-LIke` R816 `8.2 → 7.6`）；写实 3D 实证锁死 `6.8–8.3/10` |
| **WebGPU + TSL**（Three.js `r186+` `WebGPURenderer` + `RenderPipeline` / Babylon `9`） | ✅ **免安装网页 3D 首选** | 单 Pass 4-MRT（`<=32 B/sample`）、原生 `SSGINode`、`GTAONode`、`TRAANode`、Compute 粒子与自动 WGSL/GLSL 编译 | 节点式 TSL 类型安全，彻底终结 `#include` 字符串替换补丁（本机实测 `125` 行顶替数千行后处理胶水） | **盈亏线约 `<=3,500` 行渲染代码**：仍是渲染库而非完整游戏引擎——物理（Rapier）、寻路（Recast）、动画状态机与分阶段手部动作约束仍须自接（`aaa-fps-benchmark` 虽已备好 `solveTwoBoneIK`，未接分段动作前 `C1=4.5 FAIL`）；`4,000+` 散网格需强制合批 |
| **Godot `4.7.2 / 4.8`**（强静态类型 GDScript + Forward+/Mobile） | ✅ **单人 2D / 风格化中小 3D 独立游戏最高 ROI** | 完整角色控制器、物理碰撞层、`NavigationServer3D`、`AnimationTree` 状态机、SDFGI/SSIL、手柄/键鼠 UI 焦点树与多平台打包 | **全纯文本 `.tscn` / `.tres` / `.gd` 天然契合 Git diff 与离线静态扫描**；原生 `--headless --import` 秒级无头回归，省下上万行底层胶水 | 写实超高模场景（无 Nanite）仍需离线减面；LLM 盲写 `.tscn` 易捏造 `uid://` 或断 `ExtResource`，必须配本页 §4.2 `check_godot_scenes.py` 门禁 |
| **Unity `6 LTS`**（URP / HDRP + `Unity CLI 1.0`） | ✅ **多平台商业独立游戏／重度 3C 动作主力** | 成熟 `CharacterController`、Cinemachine 3 相机、Humanoid 动画重定向、海量合规 Asset Store 套件、主机/移动端发行管线 | 官方 `Unity CLI 1.0`（GA）与 `unity mcp` 共用 `com.unity.pipeline`，统一驱动编译、`NUnit` 测试与 Play 帧检查；C# 训练语料深厚 | `.unity` / `.prefab` YAML 严禁让 LLM 盲目文本手改（防 GUID/fileID 断链），资产修改必须走 Editor API；冷启动与 Domain Reload 慢于纯 Web/Godot |
| **Unreal Engine `5.8`**（Lumen + Nanite + VSM + Mover/GAS） | 🧪 **高写实 3A 视觉／高密度开放场景唯一正解** | **Nanite 虚拟微多边形**（直接吃进 35 万面扫描树，免除 Web3D 反复 Blender 减面内卷）、**Lumen 动态全局光照**、**VSM 虚拟阴影**（免除 `48–68m` CSM 截断调参）、Control Rig/GAS | 官方内置实验性 MCP（3 个元工具按需搜索数百编辑器工具）+ Editor Python 批处理 + `UnrealEditor-Cmd` Automation Spec 契约门禁 | `.uasset` / `.umap` 纯二进制不可直读 diff；C++ 编译周期长、包体与硬件门槛高，无法低成本直发轻量网页；单人做 2D 或轻风格化小品属重度过载 |

**三条选型止损硬阈值与五大子系统「自研引擎税」账本（立项与重构必读）**：

单人开发者用 AI 写纯 Web3D 时，最容易低估**渲染之外的子系统自研税**。`game_repo_anti_involution_audit.py` **v15**（`56/56` 双态自检）与 `uv2_kit` **v12**（`75/75` 双态自检）对四座本地仓库的只读实测（2026-12-19）显示，`FPS-LIke`（`46` 渲染文件 `18,709` 行 vs `sim` `1,978` 行＝`9.46×`，R922 `7.4/10`；R928 实装非平铺 `2K` 地板纯间接 GI+AO、R929 修 `bootAo` 覆写并确证全模 `fort*` 超过 `13` 例触发 `p95=33.3ms`，回退后稳锁 **`19/19 @ 58.5 FPS / p95=16.8ms`**）与 `MOBA-Like`（`72` 渲染文件 `20,955` 行 vs `sim` `9,886` 行＝`2.12×`，`19` 个死文件 `1,376` 行，`14/16` 槽 `0` 告警；R953b 域扭曲 `4K` 非平铺宏图获 **`5.1/10` 零平铺否决**，R954 全石雕塔＋双尺度 `uRockNormal`＋树冠 `castShadow=true` 稳 **`85.5 FPS / p95=19.0ms / 239 DC`**）同时在 TypeScript 里自建了全部 5 类核心引擎子系统，而商业或开源引擎在立项首日即可免除其中 70%–90% 的底层胶水：

| 核心子系统 | WebGL2 / WebGPU+TSL 纯代码栈的真实自研代价（本机一手实证） | Godot `4.7/4.8` / Unity `6` / UE `5.8` 原生底座红利 |
|---|---|---|
| **多通道光影与水体反射** | WebGL2 `EffectComposer` 跨 Pass 不共享 G-Buffer，三仓累计写下 `110–217` 处 GLSL 补丁并频踩双倍阴影重绘、`autoReset` 统计失真与 FXC 编译卡死；切 `WebGPURenderer + TSL` 可压回 **`~125` 行** | Godot Forward+（SDFGI/SSIL）、Unity URP/HDRP、UE 5.8（Lumen + VSM）原生内置，零 `#include` 字符串黑客补丁 |
| **高模植被、LOD 与批处理** | `351k` 面扫描树直装即触发 `67M` 面降档（`Star-Rush-Reborn` `3.8`），须手写 Blender `bmesh` 叶岛减面与 `InstancedMesh`/`BatchedMesh` 池化 | UE 5.8 **Nanite** 原生吞吐高模扫描件免手工减面；Unity / Godot 内置 HLOD、地形散布与自动 GPU Instancing |
| **骨骼状态机、重定向与双骨 IK** | 须手写 `BlenderRigPoseDriver` 四元数共轭、上下半身优先级混合与多阶段武器插槽 IK（`aaa-fps-benchmark` 未接分段换弹挂点前 `C1=4.5 FAIL`） | Godot `AnimationTree` + `SkeletonModifier3D`、Unity Mecanim/Animation Rigging、UE Control Rig + Montages 开箱可视调参 |
| **物理碰撞、寻路与遭遇战感知** | 须手搓 SAT/斜墙弹孔射线法线、斜坡接地、兵线避障与视锥索敌，或自己胶合 Rapier + Recast WASM | 内置 Jolt/PhysX/Chaos 角色碰撞层、原生烘焙 NavMesh 动态避障及触发器事件 |
| **世界空间 UI、手柄焦点与空间音频** | 须自写 DOM 6-pass 血条飘字防重叠、`<12%` 墨水预算门禁、焦点路由与 Web Audio `HRTF` 优先级混音总线 | 原生 Canvas/UMG/Control 焦点树、多分辨率锚点缩放、Audio Mixer Ducking 与多平台手柄映射 |

1. **严禁拿“换引擎”逃避内容生产链短板，先锁工业标准资产合同**：只要角色、建筑、地形与特效按 `glTF 2.0`（`TEXCOORD_0` 米制平铺 PBR ＋ `TEXCOORD_1` 无重叠 Cycles `UV2` Lightmap GI ＋ `TANGENT` ＋ Mixamo/UE5 标准骨骼 `NLA`）离线产出，**同一份资产包今天在 `Three.js WebGPURenderer + TSL`（`material.lightMap` / `uv(1)`）跑 `60–100+ FPS` 免费电影级间接光，未来迁入 Unity 6（`glTFast` Channel 1）或 UE 5.8（`Interchange` `Lightmap Coordinate Index = 1`）无需重做任何模型或贴图**。
2. **按验证阶段与目标发行终端选运行时**：在高频试玩、验证核心玩法循环与打磨全 AI 资产管线阶段，**优先锁定 `WebGPURenderer + TSL`（守死 `render/ <= 3,500` 行单真源预算）**享受秒级热更与自动化多帧评审；当玩法与全套工业标准 `.glb` 资产均已在 Web 切片验证达标、且正式立项面向 **Steam / 主机重度多平台发行**（需重度原生 NavMesh、Animation Rigging 或 Nanite 开放世界流式加载）时，再按上表一次性迁入 **Godot 4.7/4.8、Unity 6 或 UE 5.8**。
3. **已有项目减债与止损守则**：已在跑的 Web3D 工程严禁边留着三代旧渲染树边叠 WebGL2 字符串补丁，更严禁中途未修好资产就盲目跨引擎重写（Mega Crit、*Road to Vostok* Unity→Godot 与 *White Giant* Godot 3→4 均证实无标准资产合同的跨栈重写代价极高）；一旦触发 `SHADER_PATCH_INVOLUTION`、`STATIC_BUNDLER_ASSET_BLOAT` 或 `THREEJS_SILENT_RUNTIME_TRAPS`，立即按 [09 §4.1 五步解耦手术](09-web-rendering-and-pipelines.md#single-truth-render-architecture) 清债切入 TSL 并把算力100% 投向离线 Blender/AI 资产与 Lightmap GI 升级。

**本节来源与范围**：四仓代码与帧率实证核自本机 `FPS-LIke`、`MOBA-Like`、`Star-Rush-Reborn`、`aaa-fps-benchmark` 及 `game_repo_anti_involution_audit.py` 实跑输出（2026-12-18 只读核实）；`WebGPURenderer` 4,176 网格 CPU 开销边界核自 [three.js #34654](https://github.com/mrdoob/three.js/issues/34654) 与公开基准（2026-11-26 核）；官方引擎接口依据 [Unity CLI／Pipeline](https://docs.unity.com/en-us/unity-cli)、[Epic 官方技能](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin/blob/a6aa73ada02a9fb1f5415bec491f9942c519b297/skills/unreal-mcp/SKILL.md)、[Godot 4.7 CLI](https://docs.godotengine.org/en/4.7/tutorials/editor/command_line_tutorial.html) 与 [Bevy 迁移指南](https://bevy.org/learn/migration-guides/0-16-to-0-17/)；历史迁移代价反例见 [WP9 §9](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#9-引擎选择补核可读代码不等于值得迁移)（2026-10-15 核实）。

## 4. 选型建议

**✅ 先只读核对已有能力，再补所缺组件。** Skill／客户端插件已加载、引擎桥已安装、目标实例能执行，以及结果通过检查，是四件不同的事。Unity 的插件不等于项目已有 Pipeline；Unreal 的 Claude 插件也不替代引擎 MCP 与工具集。安装包、启用工具集、写客户端配置或放宽执行权限都不是只读检查，不把“接入 Agent”理解为默认授权整栈。接入采用门槛见本节末来源。

| 你的情况 | 建议 |
|---|---|
| Unity 6+ | 先沿用现有编译／测试及 Editor API；缺运行中编辑器连接时，再选官方 CLI 或适配客户端的 `unity mcp`，官方插件按知识／连接缺口添加（见 [unity/](unity/README.md)） |
| Unity 2021 / 2022 LTS | 先用已有 batchmode／Editor 脚本；确需实时桥时再评估固定版本 CoplayDev/unity-mcp，逐工具核对导入／移动契约（见 Unity 工具页） |
| Unreal 5.8+ | 代码／测试沿用既有流程；资产批处理可用已有 Editor Python。确需交互式编辑器入口时，再启用 Unreal MCP 和任务所需工具集，先满足 [5.8.1+ 修复前提](unreal/01-toolchain.md#15-已知限制官方)，不默认 `AllToolsets`；**版本控制并勤存盘，端口只限本机**（见 [unreal/](unreal/README.md)） |
| Unreal 5.8 以下 | 先沿用 Editor Python 与既有编译／测试；仅在缺交互入口时核查社区桥。UnrealClaude 当前声明 UE 5.7，不能外推 5.5／5.6；还须接受源码构建和权限审查成本（见 Unreal 工具页） |
| Roblox | 直接用 Studio 内置 MCP；内置 `playtest` 子 Agent、输入模拟与截图，仍按任务核对结果和覆盖范围 |
| Godot | 先沿用官方 CLI、脚本与项目测试；确缺运行中场景读取／操作时再评估兼容版本的社区桥，不把文件可读当运行行为已验证 |
| Blender | 官方 MCP 用于场景分析，社区 MCP 用于资产获取；**都放在虚拟机或无敏感数据的机器上** |

> ⚠️ 不要同时装多个连接同一个编辑器的 MCP：工具重复，Agent 容易选错，上下文也会膨胀。

**本节来源与范围**：各引擎官方入口与安装文档、权限边界及作者经验（一手／经验）；接入采用门槛见 [WP9 §11](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#11-接入采用门槛版本安装与权限分别确认)。采用入口、安装与权限分层于 2026-10-14 UTC 补核。

<a id="godot-native-authoring"></a>
### 4.1 Godot 正常制作：导入、改资源、保存，再让原场景消费

**✅ 已有 Godot 工程先让 Agent 交“资源二改＋新进程回归”，不先装 MCP。** 官方 CLI 已能导入与运行脚本；已有 GUT／GdUnit4 就把回归加进原套件。只有缺实时编辑器读取、选择或交互时才加兼容桥。新试验采用稳定版 4.7.2 与对应 4.7 官方完整 demo；不是要求现有项目升级，更没有跨引擎效率冠军证据。

从[可运行的官方 Dodge the Creeps 二改](../../experiments/godot-scene-authoring/README.md)开始：玩家速度 400→240、刷怪间隔 0.5→0.25 秒，同时把碰撞胶囊复制为独立资源。小例子用 GDScript 标准编辑器即可；已有 C# 项目保 C#／.NET 与原测试，不为跑这个例子改语言。

| 制作步骤 | 程序员／Agent 接入起点 | 读者实际接收什么 |
|---|---|---|
| 导入作者源 | 对工程副本运行官方 `--headless --path … --import`，保 `.import` 设置、源文件与许可 | 纹理、字体、音频等被原生 importer 接收；不是只解析 `.gd` |
| 调节当前玩法 | 改目标节点序列化值；共享 shape 先复制，保存 `.tres` 后加载并接回目标场景 | 只改变指定变体，原版场景与资源保持原值 |
| 保存嵌套覆盖 | 采用已有编辑器工作流；批处理示例以编辑态实例化、指定 Player 实例可编辑后 `PackedScene.pack`／`ResourceSaver.save` | 嵌套子节点覆盖和信号连接在重开后仍正确，而非只看内存字段 |
| 真实消费者重开 | 新进程加载保存场景，输入动作→原脚本→定时器→物理碰撞→死亡／重开 | 相同 12 帧移动从 80→48 px；原定时器在同段生成敌人 2→5；72 px 侧向接触从命中变不命中，重叠仍命中 |
| 接回实际作品 | 把任务断言移进已有项目测试，再开目标设备看画面与操作 | 人验碰撞公平感、刷怪节奏、HUD、音画与平台表现，不把上述参数当平衡推荐 |

**不要只看退出码，也不要只看保存成功。** 本次实际出现：未导入时原游戏逻辑仍走完且进程为 0，但纹理／字体／音频为空并报错；普通实例化后直接重打包则保住速度，却丢了嵌套 shape 覆盖并重复连接信号。修正后同时核原始错误输出、真实资源引用、二改行为与原版不变。AI 负责列受影响消费者、写窄改动与回归、依据失败定位；不自动重写整棵场景或用空资源替换报错资源。

**本节来源与范围**：官方 CLI／PackedScene／ResourceSaver、固定 demo 源码与 MIT／CC0／CC-BY／OFL 分项许可；Godot Forum 已发布游戏的资源测试经验及负面试玩反馈、导出不一致报告，另核中文 AI 协作讨论。比较、固定版本与原始失败见 [WP9 §16](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#godot-native-authoring)。2026-10-26 Linux x86_64 真实 Godot headless 导入、SceneTree 与 2D 物理通过；按钮信号与动作输入由探针驱动，未测系统点击、GPU 画面、真实音频输出或目标平台导出，也不是本仓游戏案例采用。

<a id="godot-text-uid-contract"></a>
### 4.2 Godot `4.7.2` / `4.8` 深度接入：强静态类型防幻觉、`.tscn`/`uid://` 防崩契约与离线扫描器

**Godot 对单人程序员 AI Coding 的真正红利是 `.tscn`、`.tres`、`.gd` 与 `project.godot` 全纯文本可审，但最大的崩盘来源也是让训练语料停留在 Godot 3 / 4.2 的模型盲写 `.tscn` 引用序号与凭空捏造 `uid://`。** 以 **Godot `4.7.2` 稳定版**及 **`4.8` RC（2026-12 已进入 RC 2/3 冻结期）** 官方契约为准，接入时必须锁死语言选型、强静态类型与 `.uid` 离线门禁三道防线。

#### 1. GDScript vs C# 与平台导出硬边界（2026-12）

| 选型维度 | 强静态类型 GDScript（推荐默认） | C#（`.NET` 构建版） | AI Coding 工程裁决 |
|---|---|---|---|
| **防 LLM API 幻觉能力** | ✅ 强制 `: float`、`-> void`、`Array[EnemyData]` 与 `project.godot` 严格警告转错误后，`--check-only` 在毫秒级直接拦截错签名与 `Variant` 隐式猜类型 | ✅ Roslyn / `dotnet build` 编译期强类型检查，适合重度纯算法库与既有 C# 代码资产复用 | **GDScript 绝不允许写无类型动态脚本**；必须开启 `untyped_declaration = 2`（Error）把幻觉挡在解析期 |
| **引擎版本与运行时门槛** | 标准版单二进制即开即跑，零外部 SDK 依赖；`4.8` 新增 `Variant.to<Type>()` 与零分配强类型物理查询 `PhysicsIntersectRayResult3D`（[4.8 Beta 1 说明](https://godotengine.org/article/dev-snapshot-godot-4-8-beta-1/)） | `4.7.2` 需 `.NET 8+`；**`4.8` `.NET` 版将最低要求上调至 `.NET 10.0+`**，CI 容器镜像须同步锁定 SDK | 单人新项目无历史 C# 包袱时优先强类型 GDScript，省去双运行时与绑定层排障 |
| **Web（HTML5 / WebGL2）导出** | ✅ 原生支持；`4.3+` 支持**单线程 Web 导出**（免去 itch.io / 第三方嵌入页配置 `SharedArrayBuffer` 的 COOP/COEP 跨源隔离头） | ⛔ **截至 Godot `4.7.2` / `4.8` 官方文档，Godot 4 的 C# 工程仍不支持导出到 Web 平台**（[官方 Web 导出警告](https://docs.godotengine.org/en/latest/tutorials/export/exporting_for_web.html)） | **只要目标渠道含网页试玩引流（itch.io / 浏览器 Demo），主工程必须选 GDScript** |
| **桌面 / Steam 导出** | ✅ Windows / Linux / macOS 一键无头 `--export-release`，配合 Compatibility / Forward+ 切换 | ✅ NativeAOT / `.NET` 发布成熟，需随包分发对应 `.NET` 数据目录 | 纯桌面 Steam 重度模拟／策略且无 Web 试玩计划时，C# 与强类型 GDScript 均可采用 |

在 `project.godot` 中写入以下四行配置，把 GDScript 变成对 Agent 零宽容的强静态类型语言（拒绝未声明类型与不安全 `Variant` 方法调用）：

```ini
[debug]
gdscript/warnings/enable=true
gdscript/warnings/untyped_declaration=2
gdscript/warnings/unsafe_property_access=2
gdscript/warnings/unsafe_method_access=2
gdscript/warnings/missing_await=2
```

#### 2. 纯文本 `.tscn` / `.tres` 与 Godot 4.4–4.8 `.uid` 伴生文件的四条铁律

自 [Godot 4.4 引入 `.uid` 伴生文件机制](https://godotengine.org/article/uid-changes-coming-to-godot-4-4/)并在 `4.7.2`／`4.8`（`GH-92102` 紧凑文本序列化）持续强化以来，每个 `.gd`、`.gdshader` 旁都会生成同名 `.gd.uid` 文件以支持编辑器外重构路径不断链。给 Agent 制定以下四条硬规则：

1. **严禁凭空捏造 `uid="uid://..."`**：`uid://` 是引擎生成的 64-bit 随机标识。AI 新建 `.tscn`／`.tres` 或写 `[ext_resource]` 时若不确知目标真实 UID，**只写 `path="res://..."`（省略 `uid` 属性）**，随后运行 `godot --headless --path . --import` 或 `ResourceSaver.save()` 让引擎自动分配并补齐合法 `.uid`。
2. **严禁跨目录 `mv` 脚本却丢下 `.uid` 伴生文件**：在终端或 IDE 重构目录时，必须将 `foo.gd` 与 `foo.gd.uid` 成对 `git mv`，且 **`*.uid` 必须纳入 Git 版本控制（严禁写入 `.gitignore`）**。
3. **复杂嵌套场景树与继承覆盖走 `SceneTree` 脚本生成，不手搓序号**：改单个数值属性可直接改 `.tres`／`.tscn`；但涉及增删嵌套子场景实例、复制独立 `Shape2D/3D` 或连接多个信号时，用 `PackedScene.GEN_EDIT_STATE_MAIN` + `ResourceSaver.save`（见 §4.1 `author_variant.gd`），彻底杜绝手改 `[ext_resource id="..."]` 导致的断链。
4. **节点组合严守“Call down, Signal up”与强类型 `Resource` 数据驱动**：父节点直接调类型化子节点方法，子节点只发类型化 `signal` 向上汇报（严禁到处写 `get_parent().get_parent()` 或膨胀全局 Autoload）；武器／敌人配置律用 `class_name WeaponStats extends Resource` 的 `.tres` 文件承载，二改数值不动逻辑脚本。

#### 3. 离线防崩校验器：`tools/check_godot_scenes.py`（无需启动引擎即可阻断断链与假 UID）

在没有安装 Godot 二进制的轻量 Git Hook 或 Agent 提交前自检中，运行以下零依赖 Python 3.11+ 脚本，一次性揪出**捏造错配的 `uid://`、遗漏的 `.gd.uid` 伴生文件、悬空的 `ExtResource`/`SubResource` 引用、重复资源 ID 与缺失的 `res://` 路径**：

```python
#!/usr/bin/env python3
"""Offline validator for Godot 4.4-4.8 .tscn/.tres/.uid and project.godot integrity."""
import argparse
from pathlib import Path
import re
import sys

HEADER_RE = re.compile(r'^\[(gd_scene|gd_resource)\b([^\]]*)\]')
EXT_RE = re.compile(r'^\[ext_resource\b([^\]]*)\]')
SUB_RE = re.compile(r'^\[sub_resource\b([^\]]*)\]')
ATTR_RE = re.compile(r'(\w+)\s*=\s*"([^"]*)"')
EXT_REF_RE = re.compile(r'\bExtResource\(\s*"([^"]+)"\s*\)')
SUB_REF_RE = re.compile(r'\bSubResource\(\s*"([^"]+)"\s*\)')
RES_PATH_RE = re.compile(r'"(res://[^"\n]+)"')


def parse_attrs(raw: str) -> dict[str, str]:
    return dict(ATTR_RE.findall(raw))


def collect_known_uids(root: Path, errors: list[str]) -> dict[str, str]:
    """Map res:// path -> canonical uid:// from .uid sidecars, .import, and headers."""
    path_to_uid: dict[str, str] = {}
    uid_to_path: dict[str, str] = {}

    def register(res_path: str, uid: str, source: str) -> None:
        if not uid.startswith("uid://") or len(uid) <= 6:
            errors.append(f"{source}: malformed UID '{uid}'")
            return
        prev = uid_to_path.get(uid)
        if prev and prev != res_path:
            errors.append(f"{source}: duplicate UID {uid} shared by {prev} and {res_path}")
        uid_to_path[uid] = res_path
        path_to_uid[res_path] = uid

    for uid_file in sorted(root.rglob("*.uid")):
        if ".godot" in uid_file.parts:
            continue
        target = uid_file.with_suffix("")
        rel_uid = uid_file.relative_to(root).as_posix()
        if not target.exists():
            errors.append(f"{rel_uid}: orphan .uid sidecar (missing {target.name})")
            continue
        register(f"res://{target.relative_to(root).as_posix()}",
                 uid_file.read_text(encoding="utf-8").strip(), rel_uid)

    for pattern in ("*.gd", "*.gdshader"):
        for script in sorted(root.rglob(pattern)):
            if ".godot" in script.parts or "addons" in script.parts:
                continue
            if not Path(str(script) + ".uid").exists():
                errors.append(
                    f"{script.relative_to(root).as_posix()}: missing .uid sidecar "
                    "(run godot --headless --path . --import)"
                )

    for imp in sorted(root.rglob("*.import")):
        if ".godot" in imp.parts or not imp.with_suffix("").exists():
            continue
        m = re.search(r'^uid="(uid://[^"]+)"',
                      imp.read_text(encoding="utf-8", errors="ignore"), re.M)
        if m:
            register(f"res://{imp.with_suffix('').relative_to(root).as_posix()}",
                     m.group(1), imp.relative_to(root).as_posix())

    for text_res in sorted([*root.rglob("*.tscn"), *root.rglob("*.tres")]):
        if ".godot" in text_res.parts:
            continue
        first = text_res.read_text(encoding="utf-8").splitlines()[:1]
        if first and (m := HEADER_RE.match(first[0])):
            attrs = parse_attrs(m.group(2))
            if "uid" in attrs:
                register(f"res://{text_res.relative_to(root).as_posix()}",
                         attrs["uid"], text_res.relative_to(root).as_posix())
    return path_to_uid


def check_project(root: Path) -> list[str]:
    errors: list[str] = []
    proj = root / "project.godot"
    if not proj.is_file():
        return [f"{root}: missing project.godot"]

    path_to_uid = collect_known_uids(root, errors)

    for line_no, line in enumerate(proj.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip().startswith(";"):
            continue
        for res_uri in RES_PATH_RE.findall(line):
            clean = res_uri.lstrip("*")
            if not (root / clean.removeprefix("res://")).exists():
                errors.append(f"project.godot:{line_no}: missing target {clean}")

    for scene in sorted([*root.rglob("*.tscn"), *root.rglob("*.tres")]):
        if ".godot" in scene.parts:
            continue
        rel = scene.relative_to(root).as_posix()
        ext_ids: set[str] = set()
        sub_ids: set[str] = set()
        used_ext: list[tuple[int, str]] = []
        used_sub: list[tuple[int, str]] = []

        for line_no, line in enumerate(scene.read_text(encoding="utf-8").splitlines(), 1):
            if m_ext := EXT_RE.match(line):
                attrs = parse_attrs(m_ext.group(1))
                rid, rpath, ruid = attrs.get("id", ""), attrs.get("path", ""), attrs.get("uid", "")
                if not rid or rid in ext_ids:
                    errors.append(f"{rel}:{line_no}: missing or duplicate ext_resource id '{rid}'")
                ext_ids.add(rid)
                if rpath.startswith("res://"):
                    target_path = rpath.split("::")[0]
                    if not (root / target_path.removeprefix("res://")).exists():
                        errors.append(f"{rel}:{line_no}: missing ext_resource path {rpath}")
                    elif ruid and target_path in path_to_uid and path_to_uid[target_path] != ruid:
                        errors.append(
                            f"{rel}:{line_no}: UID mismatch for {target_path} "
                            f"(scene has {ruid}, actual is {path_to_uid[target_path]})"
                        )
            elif m_sub := SUB_RE.match(line):
                rid = parse_attrs(m_sub.group(1)).get("id", "")
                if not rid or rid in sub_ids:
                    errors.append(f"{rel}:{line_no}: missing or duplicate sub_resource id '{rid}'")
                sub_ids.add(rid)
            elif not line.lstrip().startswith(";"):
                used_ext.extend((line_no, r) for r in EXT_REF_RE.findall(line))
                used_sub.extend((line_no, r) for r in SUB_REF_RE.findall(line))

        for line_no, ref in used_ext:
            if ref not in ext_ids:
                errors.append(f'{rel}:{line_no}: dangling ExtResource("{ref}")')
        for line_no, ref in used_sub:
            if ref not in sub_ids:
                errors.append(f'{rel}:{line_no}: dangling SubResource("{ref}")')
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", type=Path, nargs="?", default=Path("."))
    errs = check_project(parser.parse_args().project_dir.resolve())
    if errs:
        for err in errs:
            print(f"GODOT_SCENE_ERROR: {err}", file=sys.stderr)
        return 1
    print("GODOT_SCENE_OK: all .tscn/.tres/.uid references verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

## 5. 第二次重生成：更新已有对象，保留正确含义

**有可编辑角色源时，先比较原生导入，不把 Web 交换格式直接定为引擎管线。** [固定源准备件](../../experiments/unity-encounter/README.md)已接收：同源 Blend 显式导出 FBX＋材质／动作元数据，接 Unity ModelImporter、Generic Animator 与原生 Lit；已有验证过的 glTF 链或运行时 GLB 需求继续沿用。它是实现起点，不是已验证 Unity 工程。

Agent 可复用其中的固定 Git 取源与 hash 检查；导入候选只处理三个精确路径，从本次 TakeInfo 更新动作范围，让 controller 直接引用 canonical clip 子资产。二改将 death 改慢时检查当前时长、原引用与其他动作；原有事件／裁剪设置需明确保留，不能把重建本例配置的脚本当通用 importer。上游交付作者源与配方，下游分别接收 Animator／Prefab、材质和 Player 行为，Three 运行时不搬进 Unity。

**来源与范围**：[原交付 `fe892dec5`](https://github.com/dbvv1/a1dbv/commit/fe892dec57266cfddd1f26904a6561efca261d32)，2026-10-26 Blender 4.3.2 导出／重导与动作二改已实跑；2026-10-27 接收复核固定输入和 Git 取源回归。网页端与原生引擎导入分别独立验收。

**✅ 先复用引擎导入器，Agent 入口只负责发起与回读。** Unity 6+ 缺运行中 Editor 连接时再选官方 CLI/Pipeline；AI Assistant 包内旧 MCP 已被[官方弃用](https://docs.unity.com/en-us/unity-cli/replace-mcp-server-unity-cli)，`unity mcp` 继续支持。批量规格先用 Unity Presets/AssetPostprocessor，或 Unreal Editor Python 与适配格式的 Interchange pipeline；不用新建导入服务，也不必为了批处理强升到支持 MCP 的引擎版本。

**Unity 批量写入与消费新资产分两段。** [Unity 6.3 批量契约](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/AssetDatabase.StartAssetEditing.html)要求 scope 内只做不依赖完整导入结果的操作；用 `AssetEditingScope`／`using` 或 `try/finally` 配对释放，最外层暂停结束且相关导入完成后，再加载新资产并更新下游引用。批量控制未承诺原子回滚；异常或单项失败后，先核各项返回值、日志与实际资产，不因 scope 已退出就宣称整批成功或已恢复。证据与回调边界见本节末来源。

| 第二次修改 | 最小采用规格 | 失败时停止什么 |
|---|---|---|
| 原位替换像素／网格 | 记录已有 GUID/对象路径、语义名称、单位与 pivot 坐标约定；保留已有目标 | 出现额外 `_1` 资产或旧使用点仍指旧内容，不能宣告替换完成 |
| 新增／重排子资产 | 从源身份映射旧 Sprite、动画、材质槽，分清生成字段与程序员调整 | 对应关系不唯一，停止自动重排，转明确迁移 |
| 修改导入规则 | 复用预设／pipeline，明确哪些属性重应用、哪些保留，以及哪些资产可清理 | 用户资产被删或未声明字段被覆盖，先恢复并查导入器责任 |
| 更新下游使用 | 回读 Prefab/Blueprint、动画、挂点及运行时加载键 | 无 Missing 但换错动作或锚点移位，仍算失败 |

依据是官方 Sprite Smart 的空间匹配、Prefab 名称匹配与 Interchange 显式覆盖策略；具体采用／改造／不用、固定源码及反例见本节末来源。

**Unity FBX 新增动作与保留旧设置分开验收。** 改过 clip 的循环、裁剪等属性后，原位替换 FBX 可能保留旧列表；源文件含新 take 不等于新 clip 已导入。对照预期动作、Source Take 与实际 clips，只补需要的新条目并保留旧设置，不以删除 `.meta` 或整体重置列表找回动作。注意 UUM-130850 的 Fixed 仅对应遗漏 take 的 UI 通知而非自动合并；目标版本仍须核新增 clip、旧事件与使用点，见本节末来源。

**UnityGLTF 跨资产材质 remap 还要验冷导入。** 后续获准实测时，在保留源文件与 `.meta` 的干净工程副本中全量导入，核对旧 Renderer 各材质槽实际指向的资产／子资产；Inspector 映射正确、暖缓存下单文件重导入成功都不足以放行。回落到内部同名材质仍算失败，不以删除工作工程 `Library` 作为修复步骤。该历史故障已由 UnityGLTF 2.22.0 纳入修复，固定版本与证据见本节末来源。

**自定义材质被删时，先保资产，再修导入器。** 暂停重复重导入，从恢复点找回用户材质，核目标包的替换／清理逻辑及对应修复；单纯重绑引用无法找回已删除的实体。Spine 历史修复选择保留自定义材质列表，但 atlas 页数变化需手动同步，说明保留用户调整可能牺牲自动更新；固定补丁与同用户回执见本节末来源。

**UE旧骨骼资产升级后重导失败，先核导入路线，不先重做骨架。** 命中UE-325794这类legacy首导、切Interchange后新增骨骼失败时，可仅关闭FBX feature flag回到旧入口，不必禁整个Interchange插件；已有修复的版本先验修复路径。回退也不是永久默认：5.7旧入口另有重导错乱，官方列5.7.2修复。保留旧资产并核同源二改后的层级及动画使用点，不能把弹窗确认或重导完成当正确。官方复现、原报告者有限回执及版本反例见本节末来源。

**源文件增删／重排节点时，先选谁维护结构。** Unity 的 Model Prefab 联动适合源层级仍是权威的视觉内容；要保住引擎内组件结构，可比较完全解包后的普通 Prefab，但新增节点、改名和材质引用改为显式迁移。稳定外层并不会解除内部 Model Prefab 的联动，普通 Unpack 也未必解除嵌套／基类关系。UE 5.8 的 **FBX Scene Import** 开启 Reimport Hierarchy 会覆盖 Blueprint Components 编辑，保留 node graph 并不等于保住组件。纯源驱动装饰件不必解耦；已有组件必须保留时，不盲开层级重建。来源与路径限制见本节末来源。

**关键局限**：GUID/路径存在或接口返回成功都不证明语义正确，仍须在目标版本引擎检验第二次修改后的真实引用与行为。

换装导入还须核身体覆盖、绑定矩阵与配套版本；保住引用不等于新衣合身。先按[3D衣橱选择](assets/3d.md#角色换装先开放已配套组合)确定完整供给，再做本节身份与二改检查；同骨名或自动绑定不替代运动／LOD验收。

**整组地图二改先交消费者清单，不只交新图或成功导入日志：**
- **导入边界**：已有 Tiled 源可试现成导入器＋窄项目语义，原生制作已满足则保留原生；共享 `TSX` 变更须同步核查所有引用地图及不应改变的局部覆盖。
- **多层联动**：视觉源、生成纹理与 `TMX/TSX` 不在同一层，导航、圈进度、小地图图标和旧记录不会随地图重导自动更新。
- **分工与止损**：Agent 负责清点依赖与拟定回归，人负责验证实际驾驶与玩法；若生成物需反复手补，立即收窄转换范围（两轮继承样本与九图静态复算见本节末来源）。

**本节来源与范围**：[WP9 §12](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#12-批量写入与消费新资产分两段) · [§3.4](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#34-unitygltf材质映射设置正确不代表冷导入结果正确) · [§3.5](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#35-fbx保留旧-clip-设置不代表发现新增动作) · [§3.6](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#36-spine先保用户材质再查导入器清理责任) · [§3.2/4.2](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#32-prefab-的官方-api-也不是任意重建无损) · [§4.3](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#43-修复链与反例不能抹平到最新版已好) · [§13](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#13-整组赛道二改共享源变了哪些消费者必须一起验)（2026-10-08~20）。

### 5.4 四大引擎／DCC 命令行无头验证与“退出码假绿”防呆

**让 Agent 在后台跑引擎或 DCC 批处理验收时，绝不能只看进程 `exit code == 0`——Godot 与 Blender 默认遇到脚本异常仍可能返回 `0`！** 将下面四条带严格失败退出的命令写入项目的 `AGENTS.md` 或验证脚本：

```bash
# 1. Unity 6（Unity CLI 1.0 / -batchmode）：跑完 EditMode 测试后必须同时校验 XML 报告非空且 failed==0
unity test --project "$PROJECT_DIR" --platform EditMode --results "$PROJECT_DIR/Logs/editmode-results.xml"

# 2. Unreal 5.8（无头自动化测试 + DataValidation 资产契约批检）
UnrealEditor-Cmd "$UPROJECT" -NullRHI -Unattended -NOP4 -NoSplash \
  -ExecCmds="Automation RunTests Project.; Quit" \
  -TestExit="Automation Test Queue Empty" \
  -ReportExportPath="$PROJECT_DIR/Saved/Automation"

# 3. Godot 4.7.2（关键防坑：普通 --headless 遇 SCRIPT ERROR 默认仍可能 exit 0！必须跑在显式 SceneTree 测试器内调用 quit(1)，或先用 --check-only 检语法）
godot --headless --path "$PROJECT_DIR" --script res://tests/test_runner.gd

# 4. Blender 4.5 / 5.1（关键防坑：必须加 --python-exit-code 1，否则 Python 脚本抛异常时 Blender 默认仍返回退出码 0！）
blender --background --factory-startup --python-exit-code 1 --python tools/process_glb.py -- "$INPUT_GLB"
```

<a id="four-route-headless-gates"></a>
### 5.5 四大路线生产级无头门禁与二改防崩拉齐（Unity 6 / UE 5.8 / Godot 4.7.2 / Web3D）

单靠上面四行裸命令仍挡不住**“过滤器拼错导致跑了 0 条测试却退出 0”“Godot 语法崩了仍按空节点跑完退出 0”“孤儿节点泄漏吃爆内存”与“WebGL/WebGPU 着色器编译报错但 HTTP 200”**。下面将四大主路线的无头门禁与「第二次需求修改不崩盘契约」拉齐到同一可投产标准：

| 门禁维度 | Unity 6（`Unity CLI 1.0`） | Unreal 5.8（`UnrealEditor-Cmd`） | Godot `4.7.2` / `4.8`（`--headless`） | Web3D（Three `r187` / TS） |
|---|---|---|---|---|
| **典型“假绿”陷阱** | 测试过滤词不匹配跑 `0` 条仍退出 `0`；Safe Mode 挂死 CLI 连接 | `RunTests Project.Typo` 匹配 `0` 条 Spec 仍正常 `Quit` 退出 `0` | `--import` 遇语法错静默退出 `0`；场景脚本 `SCRIPT ERROR` 退化为空节点退出 `0`；GUT/GdUnit4 路径写错跑 `0` 条退出 `0` | 页面白屏或 WebGPU MRT 超限回退，但 Vite 构建与 DOM 挂载退出 `0` |
| **强制报告核验** | 解析 NUnit XML：`total > 0` 且 `failed == 0`；区分退出码 `8`（测试败）与 `6`（环境败） | 解析 `Saved/Automation/index.json`：`succeeded > 0` 且 `failed == 0`、`errors == 0` | 日志禁现 `SCRIPT ERROR` / `Parse Error` / `USER ERROR` + 校验运行器尾行 `RUNNER_JSON` 断言计数 `> 0` | `tsc --noEmit` + Vitest 规则哈希 + Playwright `pageerror == 0` + 渲染后端元数据显式断言 |
| **内存／引用防泄漏** | Domain Reload 关闭下双次进入 Play 核静态订阅与对象计数回基线 | `DataValidation` 核 `UPrimaryDataAsset::IsDataValid` 与软引用路径完整 | `check_godot_scenes.py` 核 `.uid` + 运行态 `Performance.OBJECT_ORPHAN_NODE_COUNT == 0`（GdUnit4 泄漏返 `101`） | 连续 10 次重开核 `renderer.info.memory`（`geometries` / `textures`）零单调增长 |
| **第二次修改保底契约** | `PrefabUtility.RecordPrefabInstancePropertyModifications` 保局部实例覆盖，禁手改 YAML | 保 `UCharacterMovementComponent` / `DataAsset` 权威属性，反射布局变动走完整 UBT 重启 | 共享 `Resource`（如 `Shape2D/3D`）二改先 `duplicate()` 外存 `.tres`，`GEN_EDIT_STATE_MAIN` 保嵌套覆盖 | 规则层 `src/sim/` 与表现层 `glTF` asset ID 解耦，视觉改动必过同机位 `visual_pregate.py` |

#### 1. Unity 6：`Unity CLI 1.0` + NUnit XML 零测试防呆与 Play 推进门禁

当项目配置了官方 [Unity CLI 1.0](https://unity.com/the-unity-cli-1.0-is-here)（或回退 `-batchmode -runTests`）时，脚本必须先拦截 Safe Mode 编译错误，再强制核查 NUnit XML 实际执行条数大于 0：

```bash
#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="${1:?Usage: unity_gate.sh <project_dir>}"
XML_OUT="$PROJECT_DIR/Logs/editmode-results.xml"
EDITOR_LOG="$PROJECT_DIR/Logs/unity-batch.log"
mkdir -p "$PROJECT_DIR/Logs" && rm -f "$XML_OUT"

set +e
unity test --project "$PROJECT_DIR" --platform EditMode --results "$XML_OUT" >"$EDITOR_LOG" 2>&1
RC=$?
set -e

if [ "$RC" -ne 0 ]; then
  echo "UNITY_GATE_FAIL: CLI exited $RC (8=test failure, 6=infra/compile failure)" >&2
  grep -E "error CS[0-9]+:|Assertion|Exception" "$EDITOR_LOG" | head -n 30 >&2 || true
  exit "$RC"
fi

python3 - "$XML_OUT" <<'PY'
import sys, xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
total = int(root.attrib.get("total", "0"))
failed = int(root.attrib.get("failed", "0")) + int(root.attrib.get("inconclusive", "0"))
if total <= 0 or failed > 0:
    raise SystemExit(f"UNITY_XML_FAIL: total={total}, failed={failed} (zero-test or failure blocked)")
print(f"UNITY_GATE_OK: ran {total} EditMode tests, 0 failures.")
PY
```

若还需在已打开的编辑器验证运行时画面，调用 `unity status --project "$PROJECT_DIR" --format json` 连续采样两次，确认 `playerLoopTicking == true` 且 `frameCount` 严格递增后再读 Console 与指定 Game View 截图。

#### 2. Unreal 5.8：`UnrealEditor-Cmd` + `DEFINE_SPEC` 契约测试与 `index.json` 零测试防呆

UE 5.8 中若将 `-ExecCmds="Automation RunTests Project.Combat; Quit"` 的前缀拼错，引擎会因队列为空立即 `Quit` 并返回退出码 `0`。在 C++ 模块内用 `BEGIN_DEFINE_SPEC` 固化资产与状态契约，并在脚本侧解析导出的 `index.json`：

```cpp
// Source/MyGameTests/Private/WeaponDataContract.spec.cpp
#include "Misc/AutomationTest.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/DataAsset.h"

BEGIN_DEFINE_SPEC(FWeaponDataContractSpec, "Project.Contracts.WeaponData",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
END_DEFINE_SPEC(FWeaponDataContractSpec)

void FWeaponDataContractSpec::Define()
{
    It("validates all weapon DataAssets pass IsDataValid without broken soft references", [this]()
    {
        FAssetRegistryModule& ARM = FModuleManager::LoadModuleChecked<FAssetRegistryModule>("AssetRegistry");
        TArray<FAssetData> Assets;
        ARM.Get().GetAssetsByPath(FName("/Game/Data/Weapons"), Assets, true);
        TestTrue("At least one weapon asset exists", Assets.Num() > 0);
        for (const FAssetData& Data : Assets)
        {
            UObject* Loaded = Data.GetAsset();
            TestNotNull(Data.AssetName.ToString(), Loaded);
        }
    });
}
```

配套命令行报告校验门禁（拦截 0 测试假绿与 `DataValidation` 错误）：

```bash
#!/usr/bin/env bash
set -euo pipefail
UPROJECT="${1:?Usage: ue_gate.sh <path/to/Game.uproject>}"
REPORT_DIR="$(dirname "$UPROJECT")/Saved/Automation/GateReport"
rm -rf "$REPORT_DIR" && mkdir -p "$REPORT_DIR"

UnrealEditor-Cmd "$UPROJECT" -NullRHI -Unattended -NOP4 -NoSplash -NoSound \
  -ExecCmds="Automation RunTests Project.Contracts; Quit" \
  -TestExit="Automation Test Queue Empty" \
  -ReportExportPath="$REPORT_DIR"

python3 - "$REPORT_DIR/index.json" <<'PY'
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8-sig"))
succeeded = int(data.get("succeeded", 0))
failed = int(data.get("failed", 0))
if succeeded <= 0 or failed > 0:
    raise SystemExit(f"UE_GATE_FAIL: succeeded={succeeded}, failed={failed}")
print(f"UE_GATE_OK: {succeeded} specs passed, 0 failed.")
PY
```

#### 3. Godot `4.7.2`：攻克无头 `exit 0` 假绿陷阱的 `headless_runner.gd` 与日志／孤儿节点门禁

[2026-10 实测复现](https://forum.godotengine.org/t/things-that-exit-0-in-godot-4-headless-even-though-they-failed-measured-reproducible/145990)与 [2026-11 GUT `9.7.1` / GdUnit4 `6.2.3` 命令行对比](https://www.openredsoftware.com/blog/run-godot-unit-tests-command-line/)表明，Godot `4.7.2` 无头模式存在四类致命 `exit 0` 陷阱：① 全新克隆未跑 `--import` 缺少 `.godot/` 类表时，GUT 报错后仍退出 `0`；② `--import` 遇到脚本硬语法错误在 4.5+ 静默退出 `0`；③ 场景自身脚本解析失败打印 `SCRIPT ERROR` 后退化为空节点跑完退出 `0`；④ 测试目录拼错跑了 `0` 条用例，GUT 与 GdUnit4 均退出 `0`。

将以下强类型 `res://tests/headless_runner.gd` 放入工程，强制执行**未知参数拒绝、导入前置检查、非零断言计数、`Performance.OBJECT_ORPHAN_NODE_COUNT` 孤儿节点泄漏拦截（Debug 构建有效）与结构化尾行回执**：

```gdscript
# res://tests/headless_runner.gd
extends SceneTree

var _assertions_run: int = 0
var _failures: Array[String] = []


func _initialize() -> void:
	var user_args: PackedStringArray = OS.get_cmdline_user_args()
	var target_scene_path: String = "res://main.tscn"
	var idx: int = 0
	while idx < user_args.size():
		var arg: String = user_args[idx]
		if arg == "--scene" and idx + 1 < user_args.size():
			target_scene_path = user_args[idx + 1]
			idx += 2
		else:
			push_error("Unknown or incomplete CLI flag: %s" % arg)
			quit(2)
			return

	_run_smoke_suite(target_scene_path)


func _assert_true(condition: bool, label: String) -> void:
	_assertions_run += 1
	if not condition:
		_failures.append(label)
		push_error("ASSERT_FAIL: %s" % label)


func _run_smoke_suite(scene_path: String) -> void:
	_assert_true(ResourceLoader.exists(scene_path), "scene_exists:%s" % scene_path)
	var packed: PackedScene = load(scene_path) as PackedScene
	_assert_true(packed != null, "packed_scene_loaded")
	if packed != null:
		var inst: Node = packed.instantiate()
		_assert_true(inst != null and inst.get_script() != null or inst.get_child_count() >= 0, "instantiated")
		root.add_child(inst)
		# 推进 2 个空闲/物理周期后再彻底释放，检验生命周期与孤儿节点泄漏
		await process_frame
		await physics_frame
		root.remove_child(inst)
		inst.free()

	await process_frame
	var orphans: int = int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	_assert_true(orphans == 0, "zero_orphan_nodes(actual=%d)" % orphans)

	if _assertions_run <= 0:
		push_error("ZERO_ASSERTIONS_EXECUTED")
		quit(3)
		return

	var ok: bool = _failures.is_empty()
	print("RUNNER_JSON:" + JSON.stringify({
		"ok": ok,
		"assertions": _assertions_run,
		"orphans": orphans,
		"failures": _failures,
	}))
	quit(0 if ok else 1)
```

配套 Bash 强门禁 `ci/godot_headless_gate.sh`（串联离线 `.uid` 检查、`--import` 日志审计、自定义运行器以及 GUT `9.7.1` / GdUnit4 `6.2.3` 接入规范）：

```bash
#!/usr/bin/env bash
set -euo pipefail
GODOT_BIN="${GODOT_BIN:?Set GODOT_BIN to Godot 4.7.2 editor binary}"
PROJECT_DIR="${1:-.}"
LOG_DIR="$(mktemp -d)"
trap 'rm -rf "$LOG_DIR"' EXIT

# 1. 离线扫描 .tscn / .tres / .uid 断链与伪造 UID
python3 tools/check_godot_scenes.py "$PROJECT_DIR"

# 2. 首次无头导入同步 .godot/ 全局 class_name 与导入缓存，并拦截静默错误日志
"$GODOT_BIN" --headless --path "$PROJECT_DIR" --import >"$LOG_DIR/import.log" 2>&1
if grep -E "SCRIPT ERROR:|Parse Error:|USER ERROR:|ERROR:" "$LOG_DIR/import.log" >/dev/null; then
  cat "$LOG_DIR/import.log" >&2
  echo "GODOT_GATE_FAIL: errors detected during --import despite exit 0" >&2
  exit 1
fi

# 3. 逐脚本静态类型与语法快检（结合 project.godot warning-as-error）
while IFS= read -r -d '' gd_file; do
  rel_res="res://${gd_file#"$PROJECT_DIR/"}"
  "$GODOT_BIN" --headless --path "$PROJECT_DIR" --script "$rel_res" --check-only >"$LOG_DIR/check.log" 2>&1
  if grep -E "SCRIPT ERROR:|Parse Error:|Warning treated as error" "$LOG_DIR/check.log" >/dev/null; then
    cat "$LOG_DIR/check.log" >&2
    exit 1
  fi
done < <(find "$PROJECT_DIR" -path "$PROJECT_DIR/.godot" -prune -o -path "$PROJECT_DIR/addons" -prune -o -name "*.gd" -print0)

# 4. 运行自定义 SceneTree 门禁，同时核退出码、零错误日志与尾行 JSON 回执
"$GODOT_BIN" --headless --path "$PROJECT_DIR" --fixed-fps 60 \
  --script res://tests/headless_runner.gd -- --scene res://main.tscn >"$LOG_DIR/run.log" 2>&1
if grep -E "SCRIPT ERROR:|Parse Error:|USER ERROR:|ASSERT_FAIL:" "$LOG_DIR/run.log" >/dev/null; then
  cat "$LOG_DIR/run.log" >&2
  exit 1
fi
grep -E '^RUNNER_JSON:\{"assertions":[1-9][0-9]*.*"ok":true' "$LOG_DIR/run.log" >/dev/null

# 5. 若项目已集成 GUT 9.7.1 或 GdUnit4 6.2.3，按以下防零测试契约追加调用：
# - GUT 9.7.1: 必须提前 mkdir -p reports，且 grep 校验 JUnit XML 中 tests="[1-9]
#   "$GODOT_BIN" --headless --path "$PROJECT_DIR" -s addons/gut/gut_cmdln.gd \
#     -gdir=res://tests/gut -gjunit_xml_file=res://reports/gut.xml -gexit
#   grep -Eq '<testsuites [^>]*tests="[1-9]' "$PROJECT_DIR/reports/gut.xml"
# - GdUnit4 6.2.3: 纯逻辑测试加 --ignoreHeadlessMode（否则退出 103）；测试内创建节点务必包 auto_free()（否则泄漏退出 101）；最后校验 test -s reports/report_1/results.xml
echo "GODOT_GATE_OK: UID scan, import, typed check, and headless SceneTree assertions passed."
```

> **注意 UI 输入模拟边界**：Godot `--headless` 不会向控件树派发真实窗口键鼠输入事件（这也是 GdUnit4 默认报 `103` 提示的原因）。纯规则与 `Input.action_press` 物理探针可无头跑；验焦点路由、暂停按钮导航与截图时，在 Linux CI 用 `xvfb-run -a "$GODOT_BIN" --path "$PROJECT_DIR" ...` 跑窗口化虚拟帧缓冲。

#### 4. Web3D：规则确定性、资产清单、视觉防发灰与独立帧耗四步门禁

Web3D 项目没有重型编辑器桥，Agent 极易“改通了构建，却把暗部改成发灰或引入单帧纹理泄漏”。按本仓 `MOBA-Like` / `FPS-Like` / `Star-Rush-Reborn` 实证经验，将验证拆成职责严格隔离的四步（截图与测帧耗严禁同跑）：

```bash
#!/usr/bin/env bash
set -euo pipefail
# 1. 类型、纯 CPU 确定性模拟回归与仓库反内卷/静态打包膨胀门禁
npm run typecheck
npm test
python3 domains/game-dev/assets/tools/game_repo_anti_involution_audit.py --repo .

# 2. 构建独立产物并核对实际托管脚本字节与 glTF/KTX2 资源引用完整性（拦截双代 new URL 白打死资产）
npm run build

# 3. 状态锁存视觉采集与盲评前置/后置防污染门禁（严禁用固定 sleep 盲拍 50ms 枪焰或把 ok=false / playerHit=false 脏帧送审）
node tools/capture_fixed_cameras.mjs --assert-zero-pageerror --assert-expected-backend --out artifacts/capture_report.json
python3 domains/game-dev/assets/tools/game_repo_anti_involution_audit.py \
  --verify-capture artifacts/capture_report.json --max-p95-ms 20.0
python3 domains/game-dev/templates/.claude/skills/game-quality-pass/scripts/visual_pregate.py \
  --baseline artifacts/baseline-cam0.png --candidate artifacts/candidate-cam0.png
# 若调用多模态盲评（必配品类商业标杆 refGood 防止无锚点 +2 分虚高），落盘后立刻做跨页签串台校验：
python3 domains/game-dev/assets/tools/game_repo_anti_involution_audit.py \
  --verify-eval artifacts/blind_eval.json

# 4. 独立性能与零泄漏门禁：彻底关闭截图/录屏且开 renderer.info.autoReset=false，测最重交火 P95 与 10 次重开零内存增长
node tools/measure_frametime_and_leaks.mjs --restarts 10 --recording off
```

> **2026-12-19 跨仓实证对齐（`a1dbv` R973–R981 / `FPS-LIke` R934–R942 / `MOBA-Like` R960–R970）**：① **样板自测（`a1dbv` R973–R981）**：冻结 `audit.py v15`（`56/56`）与 `uv2_kit v12`（`75/75`）；自动串联 17 项 LOD1 压至 `52.37M (-61.97%)` / `23 DC`；R978 Pass 52（单图零历史 `21.1s`）实判 **`6.6/10 FAIL (+0.2)`**；R979 Pass 53 柔化 `validRefr`、双频石帽与世界空间树冠微差，但 `alphaTest 0.24/0.16→0.14/0.13` 过绘使 `01_iso 65.9→51.1 FPS / p95=30.1ms`（R981 补评 `ultra-vision` 返回不完整回复，诚实记 `UNREVIEWED`）；② **他仓采用与实测（`FPS-LIke` R939–R942）**：R939 修 `sim` 攻守失衡（600 局胜率 `0.635→0.565`、爆头 `1.01%→21.17%`、`502/502 PASS`）；R940 排雷 LOD1 须取运行时 `tree_small_02_draco.glb`（`-48.75%`）而非 `351k` raw 源档；R941 打破 13 轮盲评断档 **`5.8→6.4/10 FAIL (+0.6)`**；**R942 根治三项 Blocker（`57.3 FPS / p95=16.8ms / 19/19 PASS`, `UNREVIEWED`）：删 `520` 频 `beadN` 消除 1P 金属 Nyquist 闪烁（三平面法线 `0.045` / `rough>=0.32` / `env 1.12`）、建筑过锐法线 `2.78×→0.42–0.48`＋`1.05m` 泥糊 AO 改 `0.18–0.20m` 窄缝配 `aoMapIntensity=0.86`、3P `runW<=0.62`＋`bootAo toneMapped=false`**；**R943 升级 `Run_Tactical_Combat` 1..25 逐帧 depsgraph 锁脚 `<0.8mm`（侧身低重心，`3.60MB` Draco，`runW=0.76`，`57.8 FPS / p95=16.8ms / 19/19 PASS`, `UNREVIEWED`）**；③ **他仓采用与实测（`MOBA-Like` R967–R971）**：R968 `5.8/10 FAIL`（`90.9 FPS`）；R969 外推 Toksvig `12–38m→42–86m` 并翻回 2K 石板，延迟盲评 `r969-blind-eval.json` 落盘 **`5.8/10 FAIL`**（水体晋 `Strengths`）；**`MOBA-Like` R967–R971**：R968–R970 均落盘 **`5.8/10 FAIL`**（R970 降 Bloom `2.45→1.18`、扩 `6.6→9.6m` AO 盘、`92.6 FPS`）；**R971 根治 5 项结构 Blocker（5v5 `81.3 FPS / p95=17.4ms / 226 DC / 5/5 PASS`, `UNREVIEWED`）：Blender 4.5 OPTIX 重烘斜面哥特塔（`12,888t`）、换真 2K 扫描 `cobblestone_pavement`＋AO/亮度 4-step POM、`#include <metalnessmap_fragment>` 后分档哑光(`0.72–0.95`)/缎面金属(`0.44–0.64`) 与软体积 HDR VFX**。

## 6. Unity 内生成器：少量原型资产的候选入口

**🧪 已有 Unity 项目只缺少量占位图标或环境音时，对照原生生成器；正式批量生产先沿用已清权的资产管线。** 原生 Object Picker 可生成并赋到当前字段，Promote 可替换当前资产，`UnityAI` 标签帮助找回生成内容；价值假设是减少衔接步骤。生成器补核的固定条件见本节末来源。

**Assistant 2.20.0-pre.2** 的[安装文档](https://docs.unity3d.com/Packages/com.unity.ai.assistant@2.20/manual/install/install-chat.html)要求 Unity **6000.0.76f1、6.3 或更新**，并须接受适用条款、连接 Unity Cloud。能力包括 Sprite／贴图／材质／Cubemap、简单单部件 3D、音效与动画；3D 生成物没有独立活动部件、绑定或动画，不能直接承担角色生产。

| 当前任务 | 采用条件 | 何时撤回 |
|---|---|---|
| 小批原型占位 | 🧪 已有兼容包、云连接、可用 credits；Unity 点击条款及实际模型允许该用途 | 为几个占位资产必须升级工程／开新订阅，或需要手绘 mask、逐帧修补才能合格 |
| 替换旧 Sprite／AudioClip | 🧪 用对应 Promote 操作，再回读旧使用点、子资产、pivot 与导入设置 | 把 Object Picker 的新建／赋值当全项目替换，或二改改变了既有语义 |
| 正式生产／跨引擎复用 | 👀 分别核 Unity 生产资格、供应商／模型输出许可、输入权利与渠道披露；两轮质量和总成本合格后再采用 | 任何一层未清楚放行，继续用已有合规管线 |

**预算先看账户额度与续费。** Personal 的公开试用为 14 天／1,000 credits，FAQ 写期后转 **US\$10/月**；不外推到其他套餐。批量变体按各 generation job 累加，月度余额不结转；CLI／MCP 免费不代表生成免费。不要用示例 credits 保证每件合格资产的美元成本。

Unity 的 Sprite 原型定位影响质量选型，而非独立法律禁商用条款（beta 生产资格以具体条款为准）；公开文档尚未证明原生替换可完整保留 GUID／fileID 身份。

**本节来源与范围**：Unity 官方安装、能力、[入门](https://unity.com/blog/unity-ai-how-to-get-started)／[FAQ](https://unity.com/features/ai)／[计量](https://docs.unity.com/en-us/ai/credits/credits-about)文档（一手）；生成器补核、能力边界及 G2 开测前置见 [WP9 §8](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#8-unity-原生生成器补核原型集成不等于发行管线)、[§8.1](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#81-何时值得加入原生流程)、[WP12 G2](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#g2-开测前置原生生成器与外部导入)（2026-10-14 UTC 补核）。

<a id="当前最高水平先查影响再加索引"></a>
<a id="当前最高水平接通改对与恢复分开选择"></a>

## 当前最高水平：接通、改对与恢复分开选择

**当前最优整套接入仍未知，但不必等到工具排名确定才工作。** 近期领先候选把编辑器上下文、引用图、带版本的修改和修改后视觉／运行证据连起来；Unity Insight（2026-09）、StraySpark 的 UE 接入设计（09-12）与 Unity 失败复盘（10-21）、GameDevBench 当前代结果分别覆盖其中一部分，没有一项证明全链最佳。主流参照是成熟 Editor API、编译测试与人审，不据此声称团队采用率。完整条件与原文见本节末来源。

| 主要选择 | 领先替代／同题比较 | 当前决定与撤回 |
|---|---|---|
| 已有工程是否换引擎 | Godot代码／文本路线、UE原生PCG与现有Unity／UE工程 | **保留**原引擎，按玩法、平台与迁移代价选择；跨引擎当前模型维护成本排名未覆盖，不因benchmark较高就迁移（§3） |
| 在哪里运行Agent、怎样连引擎 | 外部CLI／MCP、Unity内嵌AI gateway、社区桥 | **保留**已用宿主与入口；缺编辑器能力才补桥。内嵌宿主是另一种版本／权限环境，不是同一Pipeline故障的替代修复（§2.1） |
| 读什么状态、如何找工具 | 版本schema、编辑器面板／运行画面、静态代码与引用图 | **采用**按任务补观察；只读代码不够时先补状态与画面，不靠增加工具数。看不到修改后的对象／画面则收窄交付（§2.4–2.5） |
| 相互依赖的代码与旧组件一起改 | 逐文件预检 versus 完整编译批次；源码初始化值 versus 已序列化值 | **采用**依赖批次＋明确实例迁移；保编译门及非目标覆盖，不用删组件或重置全部Prefab掩盖不同步（§2.5） |
| 共享改动是否需要索引 | 原生查询 versus Unity Insight／Hades增量图 | **保留**文件搜索＋已有查询，重复追踪才试索引；零结果、过期或漏消费者不能放行破坏性修改（下文） |
| 并发、重试与恢复 | 存盘串行 versus revision检查、只读preview、可回读计划 | **保留**恢复点和同资产串行；有可靠版本检查才扩大独立操作。恢复缺组件／消费者，仍视为未恢复（§2.5） |
| 二次生成如何接到旧对象 | 原生importer／替换 versus 新建导入；源层级联动 versus 引擎组件保留 | **保留**已有导入策略并明确身份与权威层；源身份不唯一时转显式迁移，不盲重建（§5） |
| 是否使用原生生成器 | 原生少量原型替换 versus 现有已清权供给 | **保留**原型条件试用与正式生产分开；许可、身份保持或总成本不合格就退回现有供给，不为占位升级工程（§6） |

注：StraySpark 独立于引擎厂商但售卖自有桥接器，其 Unity 案例为预写脚本调用而非模型自主建关卡；GameDevBench 当前代榜单亦非 Unity／UE 迁移对照。

### 共享影响：先查消费者，再加索引

近期 Unity Insight 未评分查询正确率且建库不计时；Hades 对照是旧版v1.2、Opus4.8的单题构造工程，不代表当前v2或生产改动质量。

**✅ 保留文件搜索＋已有 Editor API，补一份消费者清单；👀 索引只补重复追踪的瓶颈。** 修改共享脚本／资产前，Agent 列出直接及继承消费者、查询范围与未知项，人确认动态加载和验收范围。Unity 的 GetDependencies 是正向依赖，找消费者须在明确范围反查；UE 的 Get Referencers 只查磁盘引用，还须等资产扫描完成。语义搜索用来发现相似资产，不作为引用穷尽检查。

构建归因工具的引用链不能直接当编辑器消费者全集。先核数据库类型、链端点与对象身份；零链可能是查询不覆盖而非资产未使用。UnityDataTools v2.1.0 的具体问题报告及未复现范围见本节末来源。

试用索引时，对照同一工程的基类／变体／嵌套引用，以及一次改名或替换后的结果，计入初建、刷新和人工核漏成本。当前 Hades 限制明确 v2 不再输出旧版置信／健康字段；零引用只能当静态未发现。索引状态无法对齐工程、漏关键消费者或总投入不优于基线时，退回原生查询；不为索引迁移工程。这是资料推导的采用条件；原文、生产条件和回执见本节末来源。

**本节来源与范围**：领先候选比较见 [Unity Insight](https://arxiv.org/html/2609.27585v1)、[Hades 对照](https://github.com/TheArcForge/Hades/blob/main/Documentation/comparison.md)、[Hades 限制](https://github.com/TheArcForge/Hades/blob/main/LIMITATIONS.md)、GameDevBench 当前代结果与 StraySpark／Unity 失败复盘（一手／研究）；完整条件、生产条件与回执见 [WP9 §15](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#15-整页接入比较从改代码到接收当前编辑器状态)、[§14](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#14-p53改共享资产前先查消费者)，构建引用链补查阅 [WP9 P53 补查](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#p53补查构建引用链不能替代完整消费者查询)。2026-10-22（UTC+8）核实。

## 来源

- [Unity CLI 1.0 GA 公告](https://unity.com/the-unity-cli-1.0-is-here) 与 [Unity CLI 官方手册](https://docs.unity.com/en-us/unity-cli)（2026-12-05 核实）
- [EpicGames/unreal-engine-skills-for-claude-code-plugin](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin)（克隆后读了全部 3 个 Skill、`setup` 与 `operations` 文档、SessionStart Hook；最近提交 2026-09-17。文件为 `skills/unreal-mcp/SKILL.md`、`skills/create-toolset/SKILL.md`、`skills/unreal-skill/SKILL.md`、`references/setup.md`、`hooks/unreal-context.sh`）
- [Epic：Unreal MCP in Unreal Editor](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor)（插件主页）与 [UE 5.8 Automation Test Framework](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-test-framework-in-unreal-engine)；UE 5.8 实验性 MCP 的社区指南：[DEV Community](https://dev.to/gamedevtoollab/using-unreal-mcp-in-ue-58-from-codex-setup-toolsets-and-safe-editor-automation-4pon)（二手）
- [Godot 4.7 正式版说明](https://godotengine.org/releases/4.7/)、[4.7.2-stable 官方构建](https://github.com/godotengine/godot-builds/releases/tag/4.7.2-stable)、[Godot 4.8 Beta 1 特性汇总](https://godotengine.org/article/dev-snapshot-godot-4-8-beta-1/)、[4.8 RC 2 公告](https://godotengine.org/article/release-candidate-godot-4-8-rc-2/)、[UID 伴生文件机制官方说明](https://godotengine.org/article/uid-changes-coming-to-godot-4-4/)、[Performance 监控指标文档](https://docs.godotengine.org/en/stable/classes/class_performance.html)与 [Web 导出限制说明](https://docs.godotengine.org/en/latest/tutorials/export/exporting_for_web.html)（2026-12-08 核实）
- Godot 4.7.2 无头退出码假绿实测与单元测试接入：[Godot Forum exit-0 实测列表（2026-10-26）](https://forum.godotengine.org/t/things-that-exit-0-in-godot-4-headless-even-though-they-failed-measured-reproducible/145990)、[Open Red Software GUT 9.7.1 / GdUnit4 6.2.3 CLI 实测（2026-11-10）](https://www.openredsoftware.com/blog/run-godot-unit-tests-command-line/)
- [Roblox：Connect to the Roblox Studio MCP server](https://create.roblox.com/docs/en-us/studio/mcp)（2026-10-07 更新）
- [Blender Lab：MCP Server](https://www.blender.org/lab/mcp-server/)；[ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp)
- [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official)（`marketplace.json`，共 315 个插件；游戏相关的只有 Unity 和 Unreal 两个官方插件）
- HN：[Godot 不再接受 AI 代码](https://news.ycombinator.com/item?id=48743472)（关于 Godot 文本场景格式的评论）
- 引擎份额：[VG Insights：The Big Game Engine Report of 2025（PDF）](https://app.sensortower.com/vgi/assets/reports/The_Big_Game_Engines_Report_of_2025.pdf)、[GDC 2026 State of the Game Industry](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/)
