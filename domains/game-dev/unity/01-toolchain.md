# Unity AI 工具链

> 依据（2026-12-05 复核）：[Unity CLI 1.0 正式版公告](https://unity.com/the-unity-cli-1.0-is-here)（2026-11-17）、[Unity CLI 更新日志](https://docs.unity.com/en-us/unity-cli/release-notes)及 [Unity-Technologies/unity-agent-plugin](https://github.com/Unity-Technologies/unity-agent-plugin) 仓库源码。

## 1. 官方方案

<a id="11-unity-cli-缺连接时的官方候选"></a>

### 1.1 Unity CLI ✅（1.0 正式版，Unity 6+ 实时控制与自动化首选）

**✅ 已有编译／测试与 Editor 脚本够用就继续用；需要外部 Agent 驱动运行中的 Unity 6.0+ 编辑器或统一构建自动化时，优先采用官方 Unity CLI 1.0＋Pipeline 1.0。** 2026-11-17，Unity CLI 与 `com.unity.pipeline` 正式结束 Beta 进入 **1.0 GA**，承诺 `1.x` 命令、短参数与统一 JSON 输出结构向后兼容（由最新 Unity Hub 自动安装，亦支持 Homebrew／winget／APT 与 `unity self-update` 保留最近三版回滚；接入前提仍见 [WP9 §11](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md#11-接入采用门槛版本安装与权限分别确认)）。核心能力与 1.0 关键改进：

**驱动正在运行的编辑器**（需要 Unity 6.0 及以上，项目中安装 Pipeline 包 `com.unity.pipeline`：`unity pipeline install`）：
```bash
unity status                       # 确认已连接编辑器（state 为 ready）
unity command                      # 列出编辑器暴露的命令
unity command editor_play          # 例如进入 Play 模式
unity command eval --caller plugin --skill <skill名> 'new UnityEngine.GameObject("Joe");'   # 执行任意 C#
unity recompile                    # 让运行中的编辑器重新编译并报告编译错误
unity command editor_play --project-path /path/to/Proj   # 打开了多个编辑器时要指定项目
```
- 编辑器常驻时，命令约 **200–600ms** 返回，不需要重新编译或 domain reload。
- **1.0 正式版关键工作流能力**：
  - **一键配置 Agent 与跨端同步 Skill**：`unity setup` 为 Claude Code、Codex、Grok Build、Antigravity 安装官方插件；`unity skill install --all` 与 `unity skill sync` 将官方 Skill 同步到 VS Code、Copilot、Qwen Code、OpenCode 等任意本机 Agent；
  - **模态弹窗可见与应答（消除无人值守挂死）**：1.0 可检测并响应阻塞编辑器的隐藏弹窗，且提供明确退出码区分编辑器繁忙、弹窗阻塞与网络异常，CI 下永不交互挂起；
  - **就绪等待、帧推进与审查工具**：`unity projects create` 默认写入 Pipeline 包，`unity open --until-ready` 等待编辑器就绪后再接命令；Play 模式下 `unity status --format json` 返回 **`frameCount` 与 `playerLoopTicking`**（[官方字段契约](https://github.com/Unity-Technologies/unity-agent-plugin/blob/cf6b2da24e424b0a60d560a57f39f676cb6f79f3/skills/unity-cli/references/integration-advanced.md#status)）；`unity vcs` 将场景／Prefab 变更解析为可读资产名；`unity projects audit` 运行 Project Auditor 输出健康报告；`unity docs cache add` 缓存离线文档；Build Server 许可证现已正式覆盖无头／容器化 Agent 自动化。
- 可以用 `[CliCommand]` 和 `[CliArg]` 特性**自定义**暴露给 Agent 的命令。

**无头运行、测试、构建**：
```bash
unity run  <proj> -- -executeMethod Builder.Build        # 自动 batchmode，不要自己加 -batchmode/-quit
unity test <proj> --mode EditMode --filter "MyGame.Combat" --output ./results/edit.xml
unity test <proj> --affected --since origin/main         # 只跑受改动影响的测试
unity test <proj> --shard 2/5                            # CI 分片
unity test <proj> --report-format nunit,junit --coverage
unity build --target StandaloneWindows64 --output-path ./Build/Game.exe --format github
```
- 退出码：`unity test` 返回 **8 = 有测试失败**，**6 = 基础设施问题**（编译错误、License、崩溃、超时）。CI 可以只重试 6、不重试 8。
- `unity commands --grep <关键词>` 搜索命令；CI 中用 `UNITY_SERVICE_ACCOUNT_ID` / `UNITY_SERVICE_ACCOUNT_SECRET` 认证。

**MCP 模式**：
- `unity mcp` 以 stdio 方式启动 MCP 服务器，把编辑器命令暴露为工具；`unity mcp configure <客户端>` 一步写入配置。
- 配置 Claude Code 时，如果已经启用的插件里有同样的 `unity mcp` 服务器，它会提示并跳过，避免**重复注册**。
- `unity bug mcp`（等同于 `unity mcp configure --server issue-tracker`）：把 **Unity Issue Tracker** 接给 AI，让它在你报 bug 之前先查是不是已知问题。

**已知的坑（官方 Skill 原文）**：
| 坑 | 处理 |
|---|---|
| **Safe Mode**：项目有编译错误时编辑器以 Safe Mode 启动，Pipeline 包不加载，CLI 连不上；`unity recompile` 退出码为 7 | 运行 `unity pipeline list` 确认；从 Editor.log 过滤出 `error CS####`，修正源码后重启 |
| **Play 模式不等于运行正常**：失去焦点的编辑器可能停在第 1 帧，`unity status` 仍显示 playing，截图可能是冻结的画面 | 按官方 `playmode-verification-loop` 流程：确认帧在推进 → 截图 → 读 Console → 用 `eval` 实时调整 |
| 沙箱中的 Agent 可能看不到正在运行的编辑器 | 不要据此判断编辑器没开 |
| CLI 版本旧，会出现像是“文档写错了”的失败 | 查官方 release notes，记录 CLI/Pipeline/Editor 版本并受控升级，不把最新版视为资产兼容保证 |

**✅ CLI／MCP 按客户端能力二选一，不当作故障回退。** 官方 CLI／MCP 的运行中 Editor 操作共用项目 Pipeline；Safe Mode 导致包未加载时，换 `unity mcp` 仍无法驱动它，应由已有文件工具／操作者依据编译日志修复 `.cs` 后恢复连接。已有原生 Editor 脚本满足任务就继续用；这不推断第三方桥也共用同一故障域。

**测试与截图须读结果。** 官方 beta.13 已声明修正异步 `run_tests` 启动时误显示“0/0 passed”，启动后仍须按 `test_status` 取得终态与实际执行范围；不要把这条异步 Editor 命令和上方 `unity test` 的退出码混为一谈。`unity mcp` 的视图截图在主线程不响应时可回退为整个桌面，必须核返回说明与其他窗口隐私，不能当指定 Game View 已验证。来源与限定见 [WP9 §10](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md#10-入口可调用不等于编辑与验证闭环)。

### 1.2 Unity 官方 Agent 插件 🧪（按知识缺口添加）

安装以下插件前先确认需要这些 Skill；官方 Skill 含安装 CLI／Pipeline 的流程，不能把加载知识视为批准后续安装或执行任意 C#。插件采用 Unity Companion License，仅限其许可允许的 Unity-dependent projects，不是通用 MIT 库。

```bash
# Claude Code
/plugin marketplace add Unity-Technologies/unity-agent-plugin
/plugin install unity@unity-agent-plugin        # 也已收录进 Claude 官方插件市场
# Codex
codex plugin marketplace add Unity-Technologies/unity-agent-plugin
codex plugin add unity@unity-agent-plugin
```
- 发布于 2026-09-09；**要求 Unity 6 及以上**；项目需要处在版本控制下。
- 33 个 Skill（2026-10-03 仓库快照）：

| 类别 | Skills |
|---|---|
| 工具与项目 | `unity-cli`、`new-unity-project`、`unity-package-management`、`generate-editor-search-query` |
| UI | `ui`、`ui-ugui`、`ui-uitk`、`ui-imgui`、`optimize-text-mesh-pro` |
| 2D | `2d-pixel-perfect`、`sprite-editor`、`sprite-segment-3x3grid`、`manage-sprite-atlas`、`tilemap-palette-create`、`tilemap-ruletile-createempty`、`tilemap-ruletile-createfromsegment` |
| 渲染 | `migrate-birp-to-urp`、`urp-postprocessing`、`validate-urp-render-graph-renderer-feature`、`shader-graph-create-custom-node` |
| 物理与导航 | `physics-3d-collision`、`initialize-ai-navigation` |
| 音频 | `audio-setup-mixers`、`optimize-audio` |
| 多人与服务 | `setup-multiplayer-services`、`setup-vivox-voice-chat`、`build-live-game` |
| 商业化 | `implement-in-app-purchases`、`levelplay-unity-integration` |
| 其他 | `optimize-web`、`localization`、`build-gtk`、`asset-transformer-toolkit` |

- 其他 Agent（Cursor、Copilot、Cline 等）可以用 `npx skills add Unity-Technologies/skills` 安装同一套 Skill。
- Pipeline 包里还带了一个更深入的 `unity-pipeline` Skill，用 `unity skill install <client> --local` 复制出来。

**评价**：这些 Skill 偏重**功能搭建**（UI、2D、URP、服务接入），对**大型项目的代码架构、重构、性能**帮助有限，这部分仍然要靠项目自己的 AGENTS.md、Skill 和评审子 Agent（见本目录 templates）。

### 1.3 编辑器内 Assistant 与已弃用的旧 MCP

**🧪 有编辑器内对话／生成需求时再选 Assistant，外部 Agent 确缺实时连接时再评估免费 CLI/Pipeline。** 当前[官方 FAQ](https://unity.com/features/ai)区分编辑器内 Assistant（消耗点数，Personal 试用后 $10/月）、不消耗 Unity 点数的第三方 AI gateway，以及免费的 CLI、MCP server 和官方插件。

**⛔ 不再新用 `com.unity.ai.assistant` 包内 MCP server。** [官方迁移说明](https://docs.unity.com/en-us/unity-cli/replace-mcp-server-unity-cli)已将其弃用，替代者是基于 Pipeline 的 `unity mcp`；该 CLI MCP 模式继续支持。能可靠执行 shell 时也可直接用 CLI；同时保留 Assistant 的项目需留意官方注明的 2.13+ 共存修复。

### 1.4 其他官方
- [Unity-Technologies/industry-ai-workflows](https://github.com/Unity-Technologies/industry-ai-workflows)：实验性插件市场，面向 Asset Manager、Asset Transformer（CAD/3D 处理）、管线自动化。
- Claude 官方市场里还有 Epic 的 `unreal-engine-skills-for-claude-code`，和 Unity 方案的对比见 [01 引擎工具链对比](../01-engine-integration.md)。

## 2. 社区 MCP

| 项目 | Unity 版本 | 特点 | 评级 |
|---|---|---|---|
| [CoplayDev/unity-mcp](https://github.com/CoplayDev/unity-mcp)（MCP for Unity） | 2021.3 LTS – 6.x | 最流行（约 1.4 万星）；资产、场景、脚本、测试、Profiling、构建；需要 Python 3.10+ 和 uv | 🧪 **旧版 Unity 的候选桥，逐工具核对契约** |
| [IvanMurzak/Unity-MCP](https://github.com/IvanMurzak/Unity-MCP) | — | 70+ 工具；**支持运行时（游戏内）接入 LLM**；一行特性就能定义自定义工具 | 🧪 需要运行时 AI 时用 |
| [CoderGamester/mcp-unity](https://github.com/CoderGamester/mcp-unity) | 6+ | Node.js + WebSocket；30+ 能力 | 👀 |

**社区实测反馈**（classmethod 的两篇实测文章）：
- 3D 场景修改：能摆放几何体，但**接不上已有环境、美术风格不一致**（材质不统一、门洞对不上、室内没灯、比例错误、Static 标记没设）；
- 2D 复杂玩法：**“代码看起来没问题，但游戏实际不可玩”**；不过在性能问题上能做出合理的架构调整（预分配 1500 发子弹的对象池、用手算距离替代物理计算）。
- **结论**：AI 擅长代码和结构性工作，**不擅长美术一致性和手感**。验收必须实际玩一遍。

## 3. 选型建议

| 场景 | 推荐 |
|---|---|
| Unity 6+，用 Claude Code 或 Codex | 已有 Editor API／编译测试满足就沿用；缺实时连接再评估官方 CLI/Pipeline，不能可靠用 shell 时选其 MCP；缺领域知识再加官方插件 |
| Unity 2021 / 2022 LTS | 先沿用 batchmode／Editor 脚本；确缺实时入口时再评估固定版本 CoplayDev/unity-mcp。包声明最低 2021.3 不等于全版本／全工具实测通过；替换遵循下节 |
| 需要游戏运行时接 LLM（NPC 等） | IvanMurzak/Unity-MCP |
| 在编辑器内对话、做小任务 | Unity AI Assistant，或用 AI Gateway 接入 Claude |
| CI | `unity test` / `unity build`（退出码对 CI 友好） |

> ⚠️ 不要同时装多个 Unity MCP 或桥接工具：工具会重复，Agent 容易选错，上下文也会膨胀。

## 4. 批量导入与二次替换

**✅ 采用已有 importer 和明确的字段所有权；🧪 社区桥只补所缺入口。** Coplay 10.3.0 固定源码的 `import_model_file` 在目标同名文件存在时添加 `_1` 等后缀，适合导入候选新模型，不能当原位替换；`manage_asset` 的 import 是另一条已知路径重导入入口。其 move/rename 处理器还有与 Unity `MoveAsset` 返回契约相反的判定，属于**源码层潜在误报，未实测**；该 move/rename 误报路径应先修正并验证，结果不明确时按原 GUID 回读路径，不盲重试。固定 SHA、外围包装及测试范围见 [WP9 研究](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md)。

**✅ 导入规格先用 Presets，持续规则才加 AssetPostprocessor。** Unity [官方目录 Preset 示例](https://docs.unity3d.com/6000.0/Documentation/Manual/DefaultPresetsByFolder.html)已有规则优先级及依赖追踪扩展，可处理 preset 变化后旧资产重导入；只把项目明确归导入器管理的字段交给规则，保留自定义 pivot、材质 remap 与状态机。普通 PNG 沿用 TextureImporter/Data Provider；确实使用 Aseprite 源文件时再评估兼容官方包与层 UUID。

FBX 二改还须分别核旧 clip 设置与预期新增动作；改过导入属性后，新 Source Take 可能未进入 clips，不能靠整体重置列表处理。具体取舍与修复范围见 [引擎接入 §5](../01-engine-integration.md#5-第二次重生成更新已有对象保留正确含义)。

官方 Sprite Smart 按矩形重叠复用旧对象，重排后可能保留 ID 却改变含义；仍须核对源语义、子资产、锚点及旧使用点。

### 4.1 `Unity CLI 1.0` 无人值守门禁包装与字段所有权后处理器

**不要让 Agent 直接裸调 `unity recompile` 后只看标准输出文字——必须按官方退出码契约（`0` 成功、`6` 基础设施错误、`7` Safe Mode / 无法连接、`8` 测试失败）分流，并在导入管线里守住「人工调过的 Pivot / Clip 事件不被重导入冲掉」的字段边界。**

1. **带 Safe Mode 日志自动回退的 `Unity CLI 1.0` 门禁脚本（`scripts/unity_gate.sh`）**：

```bash
#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${1:-.}"
TEST_FILTER="${2:-}"
LOG_PATH="${PROJECT_DIR}/Logs/ai-gate-editor.log"
mkdir -p "${PROJECT_DIR}/Logs"

set +e
unity recompile "${PROJECT_DIR}" --format json > "${PROJECT_DIR}/Logs/recompile.json"
RC=$?
set -e

if [ "${RC}" -eq 7 ]; then
  echo "[FAIL] Unity Editor 处于 Safe Mode 或 Pipeline 未就绪 (exit=7)，回退执行离线 batchmode 抓取编译错误..." >&2
  "${UNITY_EDITOR:-unity-editor}" -batchmode -nographics -quit -projectPath "${PROJECT_DIR}" -logFile "${LOG_PATH}" || true
  grep -E "error CS[0-9]+:" "${LOG_PATH}" >&2 || tail -n 60 "${LOG_PATH}" >&2
  exit 7
elif [ "${RC}" -ne 0 ]; then
  cat "${PROJECT_DIR}/Logs/recompile.json" >&2
  exit "${RC}"
fi

FILTER_ARGS=()
[ -n "${TEST_FILTER}" ] && FILTER_ARGS=(--filter "${TEST_FILTER}")
unity test "${PROJECT_DIR}" --mode EditMode "${FILTER_ARGS[@]}" --output "${PROJECT_DIR}/Logs/editmode.xml"
```

2. **只管压缩规格、不冲掉人工 Pivot 与 FBX 动画事件的 `AssetPostprocessor` 范式**：

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

/// <summary>
/// 仅对首次导入或纹理压缩预算字段施加强约束，绝不覆盖已有自定义 Sprite Pivot / FBX Clip Events。
/// </summary>
public sealed class ScopedAssetBudgetPostprocessor : AssetPostprocessor
{
    private const string CombatTexPrefix = "Assets/_Project/Art/Combat/";

    private void OnPreprocessTexture()
    {
        if (!assetPath.StartsWith(CombatTexPrefix)) return;
        var importer = (TextureImporter)assetImporter;
        // 首次导入才写入默认类型与 Mip 策略；后续重生成 PNG 时保留设计师已调好的 spritePivot / spriteBorder
        if (importer.importSettingsMissing)
        {
            importer.textureType = TextureImporterType.Default;
            importer.mipmapEnabled = true;
        }
        var pcSettings = importer.GetPlatformTextureSettings("Standalone");
        pcSettings.overridden = true;
        pcSettings.maxTextureSize = Mathf.Min(pcSettings.maxTextureSize > 0 ? pcSettings.maxTextureSize : 2048, 2048);
        pcSettings.format = TextureImporterFormat.BC7;
        importer.SetPlatformTextureSettings(pcSettings);
    }
}
#endif
```

## 来源

- [Unity-Technologies/unity-agent-plugin](https://github.com/Unity-Technologies/unity-agent-plugin)（`skills/unity-cli/SKILL.md` 与 `references/`）
- [Unity-Technologies/skills](https://github.com/Unity-Technologies/skills)
- [Unity plugin – Claude 插件目录](https://claude.com/plugins/unity)
- [Unity CLI 更新日志](https://docs.unity.com/en-us/unity-cli/release-notes)、[Unity CLI 参考](https://docs.unity.com/en-us/unity-cli/unity-cli-reference)、[Unity MCP 官方博客](https://unity.com/blog/unity-ai-mcp-how-to-get-started)
- [Simon Willison：2026 in LLMs](https://simonwillison.net/2026/Sep/27/2026-in-llms-so-far/)（关于用 Agent 做游戏的观察）
- 社区实测：[Claude Code 改 TPS 游戏](https://dev.classmethod.jp/en/articles/unity-mcp-tps-game-claude-code-modification/)、[2D 游戏压力测试](https://dev.classmethod.jp/en/articles/unity-mcp-claude-code-2d-game-verification/)（二手）
