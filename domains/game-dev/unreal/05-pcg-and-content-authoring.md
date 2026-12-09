# 内容作者工具与 PCG 5.8：DataAsset、无损手改程序化与资产校验

**✅ 先把玩法与关卡配置收敛到带 `IsDataValid` 强校验的 `UPrimaryDataAsset`／`DataTable`，用 Editor Utility Widget 或 Details 自定义补齐单位与一键预览；大面积地貌与遭遇散布采用 UE 5.8 `PCG` 框架，并利用 5.8 新增的“程序化结果之上非破坏手动编辑分层契约”兼顾量产效率与关卡主理人手感。** 不要让 Agent 直接拼接二进制 `.uasset`，也不要为了做一张刷怪表先搭一套脱离引擎资产引用的外部 JSON 后台。Unity 对照见 [Unity 内容作者工具](../unity/05-content-authoring-tools.md)，定义与存档分离原则沿[数据驱动架构](../05-gameplay-architecture.md#4-数据驱动定义实例存档分开)。

本页基于 Epic 官方 UE 5.8 发布说明、PCG／Procedural Vegetation Editor（PVE）／Dynamic Wind 文档与 Data Validation API 整理；未在当前 Linux 容器运行 Unreal Editor，PCG 图求值耗时、Nanite 植被骨骼风场开销与 World Partition 流式边界须在目标工程实测。

## 1. 四类内容生产需求怎么选底座（UE 5.8）

UE 5.8 将内容作者工具链往前推了一大步：**PCG 框架**支持在保留上游程序化规则的同时对生成数据与构件做非破坏手动编辑（配合新增的 **Data Overrides** 审查窗口与 CRC 缓存提速），原生支持 `Array`／`Struct`／`Set`／`Map` 复杂元数据属性与内嵌子图（Embedded Subgraphs），且运行时生成调度器降低了最高 30% 游戏线程开销（可通过 `pcg.RuntimeGeneration.TimeBetweenRuntimeGenSchedulerTicks` 调节调度间隔）；实验性 **Procedural Vegetation Editor（PVE）** 可在编辑器内直接生长带骨骼与 **Dynamic Wind** 物理风场数据的 **Nanite Foliage**；实验性 **Mesh Terrain** 则突破传统 2.5D 高度图限制支持悬崖倒挂与穿山隧道（原生对接 World Partition 与 OFPA）。

| 内容创作任务 | 推荐底座（UE 5.8） | 取舍与排雷边界 |
|---|---|---|
| 武器、技能、敌人、遭遇波次等结构化参数 | ✅ **`UPrimaryDataAsset`**（配 `UPROPERTY` 元数据 `ClampMin`／`Units`／`EditCondition` + **`DataValidation` 插件**） | 原生支持 Asset Manager 异步按需加载与强类型软引用（`TSoftObjectPtr`／`TSoftClassPtr`）；纯扁平千行数值表再配 CSV 驱动的 `UDataTable` |
| 森林、废墟、道路沿线散点、建筑街区生成与局部精修 | ✅ **UE 5.8 `PCG Framework`**（Spline／Surface Sampler + 排除体积 + 5.8 节点级非破坏手动覆盖） | 用确定性 `Seed` 与规则图铺底，关键战斗掩体和开门净空由独立锚点与排除层硬隔离，局部碎石微调走 5.8 非破坏 Data Overrides |
| 单人项目缺高质量可交互植被，需适配 Nanite 与风场 | 🧪 **UE 5.8 `Procedural Vegetation Editor`（PVE，Experimental）+ `Dynamic Wind`** | 导出 `Instanced Skinned Mesh`（ISKM）在 GPU 按骨骼质量与迎风面积解算摇摆与颤动，免去传统材质 WPO 拖慢光追/VSM 的痛点；须严控单树骨骼数与回退网格 |
| 含悬崖探出部、浮空岛、穿山隧道的大尺度 3D 地形 | 👀 **UE 5.8 `Mesh Terrain`（Experimental）** | 真 3D 网格地形，支持非破坏性修改器栈、PCG 互操作与 OFPA 协作；因仍标为实验性，近期正式发行的保守项目仍以成熟 `Landscape`＋岩石 Nanite 静态网格拼装为主 |
| 让 AI Agent 批量创建或检查编辑器资产 | ✅ **Editor Python（`unreal` 模块）+ `DataValidation` Commandlet**（探索性大改先放进 **5.8 Sandboxes**） | 批量 Python 脚本确定性远高于每次走大模型对话点按钮；探索性生图或刷关卡先在 5.8 Sandbox 隔离区试错，验收合格再挑选合回主内容目录 |

**依据**：[Unreal Engine 5.8 发布公告（2026-06-23）](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available)、[UE 5.8 Release Notes（PCG & PVE）](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-8-release-notes)、[Procedural Vegetation Editor 官方文档](https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine)、[Dynamic Wind for Nanite Foliage 文档](https://dev.epicgames.com/documentation/unreal-engine/dynamic-wind-for-nanite-foliage-in-unreal-engine)、[UE Data Validation 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine)；核实截至 2026-12-08。

## 2. 首版可交付作者链：`UPrimaryDataAsset` 强校验契约

**好的作者工具把“不会填错、不会断链、不会撑爆同屏预算”写进 C++ 资产基类契约，让人类设计师专注调体验、让 Agent 跑无头门禁。** 在 `.uproject` 启用内置 `DataValidation` 插件后，为遭遇定义重写 `GetPrimaryAssetId` 与 `IsDataValid(FDataValidationContext& Context)`，通过 `AssetRegistry` 在不触发重型同步加载的前提下核实软引用目标资产在磁盘上真实存在：

```cpp
// EncounterDataAsset.h —— 带单位元数据、同屏预算护栏与磁盘存在性校验的作者源基类
#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameFramework/Character.h"
#include "EncounterDataAsset.generated.h"

USTRUCT(BlueprintType)
struct FEncounterWaveConfig {
  GENERATED_BODY()

  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Wave")
  TSoftClassPtr<ACharacter> EnemyClass;

  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Wave", meta = (ClampMin = "1", ClampMax = "50"))
  int32 SpawnCount = 4;

  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Wave", meta = (ClampMin = "0.1", Units = "s"))
  float SpawnIntervalSeconds = 1.2f;
};

UCLASS(BlueprintType)
class MYGAME_API UEncounterDataAsset : public UPrimaryDataAsset {
  GENERATED_BODY()

public:
  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Identity")
  FName EncounterId;

  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Budget", meta = (ClampMin = "1", ClampMax = "60"))
  int32 MaxConcurrentAlive = 16;

  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Budget", meta = (ClampMin = "200.0", Units = "cm"))
  float ArenaRadiusCm = 2500.0f;

  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Wave")
  TArray<FEncounterWaveConfig> Waves;

  virtual FPrimaryAssetId GetPrimaryAssetId() const override {
    return FPrimaryAssetId(TEXT("Encounter"), GetFName());
  }

#if WITH_EDITOR
  virtual EDataValidationResult IsDataValid(FDataValidationContext& Context) const override;
#endif
};
```

```cpp
// EncounterDataAsset.cpp
#include "EncounterDataAsset.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Misc/DataValidation.h"

EDataValidationResult UEncounterDataAsset::IsDataValid(FDataValidationContext& Context) const {
  EDataValidationResult Result = Super::IsDataValid(Context);

  if (EncounterId.IsNone()) {
    Context.AddError(FText::FromString(TEXT("EncounterId 不能为空，必须指定全局唯一标识。")));
    Result = EDataValidationResult::Invalid;
  }
  if (Waves.IsEmpty()) {
    Context.AddError(FText::FromString(TEXT("Waves 至少需要配置 1 个波次。")));
    return EDataValidationResult::Invalid;
  }

  const IAssetRegistry& AssetRegistry =
      FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();

  int32 TotalEnemies = 0;
  for (int32 Index = 0; Index < Waves.Num(); ++Index) {
    const FEncounterWaveConfig& Wave = Waves[Index];
    if (Wave.EnemyClass.IsNull()) {
      Context.AddError(FText::Format(
          FText::FromString(TEXT("Waves[{0}].EnemyClass 为空软引用。")), Index));
      Result = EDataValidationResult::Invalid;
    } else {
      const FSoftObjectPath AssetPath = Wave.EnemyClass.ToSoftObjectPath();
      const FAssetData AssetData = AssetRegistry.GetAssetByObjectPath(AssetPath.GetWithoutSubPath());
      if (!AssetData.IsValid()) {
        Context.AddError(FText::Format(
            FText::FromString(TEXT("Waves[{0}] 引用的蓝图资产在磁盘不存在：{1}")),
            Index, FText::FromString(AssetPath.ToString())));
        Result = EDataValidationResult::Invalid;
      }
    }
    if (Wave.SpawnCount <= 0 || Wave.SpawnIntervalSeconds < 0.1f) {
      Context.AddError(FText::Format(
          FText::FromString(TEXT("Waves[{0}] 刷怪数量或间隔越界（须 >=1 且间隔 >=0.1s）。")), Index));
      Result = EDataValidationResult::Invalid;
    }
    TotalEnemies += Wave.SpawnCount;
  }

  if (TotalEnemies > MaxConcurrentAlive * 6) {
    Context.AddWarning(FText::Format(
        FText::FromString(TEXT("总刷怪量（{0}）超过同屏上限（{1}）的 6 倍，请复核单场遭遇时长。")),
        TotalEnemies, MaxConcurrentAlive));
  }
  return Result;
}
#endif
```

## 3. UE 5.8 PCG 非破坏手动编辑分层契约与 PVE／Mesh Terrain 红线

**绝不能把“设计师手摆的核心战斗掩体”与“PCG 随手撒的林间碎石”混在同一层状态里——否则 Agent 或美术改一次上游采样密度，整场 Boss 战的掩体动线就会被重跑冲毁。** 在 UE 5.8 落地程序化关卡时，必须严格执行三层数据隔离契约：

```mermaid
flowchart LR
  Anchor["第 1 层：手工玩法锚点层（遭遇出生点 / 必经门洞 / 核心掩体 + Tag: PCG_Exclude_Combat）"] -->|"Difference 空间硬裁剪"| Base["第 2 层：PCG 确定性规则层（固定 Seed + Surface/Spline 采样 + 子图参数）"]
  Base -->|"标记可编辑节点 + Data Overrides 窗口追踪"| Edit["第 3 层：UE 5.8 PCG 非破坏手动覆盖层（单实例点选剔除 / 位移微调 / 局部恢复）"]
  Edit --> Out["最终 ISM / ISKM 实例化输出（OFPA 独立文件入库，互不锁死）"]
```

| 分层归属 | 承载对象与引擎机制 | 谁允许改、重跑 PCG 时会发生什么 |
|---|---|---|
| **第 1 层：手工玩法锚点与禁区层** | 独立关卡 Actor（刷怪点、剧情交互物、战术主掩体）及带 `PCG_Exclude_Combat` Tag 的 `Box`/`Spline` 排除体积 | 仅关卡设计师或明确关卡布局任务可改；PCG 采样后首步通过 `Get Actor Data` + `Bounds Modifier` + `Difference` 硬裁禁区，**上游重跑 100 次也绝不刷进一棵树**（同 [Web 3D 地貌净空退让](../09-web-rendering-and-pipelines.md#webgpu-tsl-production-lessons)） |
| **第 2 层：PCG 确定性程序铺底层** | `UPCGComponent`（显式非零 `Seed`）+ 5.8 **Embedded Subgraphs** + `Array`/`Struct`/`Map` 复杂属性驱动 | 技术美术维护子图，关卡作者或 Agent 只调暴露的坡度、密度和物种权重参数；固定 `Seed` 保证跨机器与 CI 无头重算输出包围盒与实例数严格可复现 |
| **第 3 层：UE 5.8 非破坏手动覆盖层** | Graph 中显式标为可手动编辑的节点 + 视口点选剔除/挪位 + **Data Overrides** 审查窗口 | 仅用于微调挡视线的单棵树或穿模碎石；微调网格表与缩放时 5.8 CRC 缓存保留手改，但**若大幅修改上游 Sampler 网格步长导致点拓扑重排，旧点覆盖可能失效**，关键战斗掩体严禁只靠本层支撑 |

**多人与多 Agent 并行编辑关卡协作约定：** 开启 World Partition 与 **One File Per Actor（OFPA）** 后，第 1 层的手摆遭遇锚点各自保存为独立的 `__ExternalActors__` 文件，而 PCG 分区实例按 Grid Cell 拆分——设计师手调遭遇波次锚点与 Agent 在 **5.8 Sandbox** 中重跑外围森林 PCG 参数互不抢占同一二进制锁。

**实验性 PVE（Nanite 植被风场）与 Mesh Terrain 生产红线及回退路径：**

| 实验特性（UE 5.8） | 核心收益与运行时链路 | 显存／面数／管线红线与安全回退路径 |
|---|---|---|
| **`Procedural Vegetation Editor`（PVE）+ `Dynamic Wind`** | 编辑器内从零生长或从外部 DCC 网格提取骨架，导出 **Nanite Foliage**，由 **`Instanced Skinned Mesh`（ISKM）+ `Wind Transform Provider`** 在 GPU 按骨骼质量与迎风面积计算主干摇摆（Sway）与叶片颤动（Flutter），彻底告别材质 WPO 撑大光追包围盒 | ① 单棵乔木骨骼数严控在 `64–128` 根以内，中远景灌木导出为普通静态 Nanite 网格并设 `Nanite Pixel Programmable Distance`；② 局部灯必关 Nanite 阴影细分（`r.Shadow.Virtual.Nanite.AllowTessellationLocal 0`）防狂风每帧刷爆 VSM 脏页；③ **UE 5.8 Path Tracer 暂不求值 ISKM 骨骼风场**（离线路径追踪会静止），且 PVE 手工修枝属导出前破坏性操作，必须入库保留源 PVE Graph |
| **`Mesh Terrain`（真 3D 网格地形）** | 突破 2.5D 高度图限制创建悬崖探出部、浮空岛与穿山洞穴，带非破坏性修改器栈并原生集成 Nanite、PCG、World Partition 与 OFPA | 仍标 Experimental；年内要正式发售的主力关卡若无大规模洞穴倒挂刚需，默认回退 **`Landscape` + 模块化悬崖 Nanite StaticMesh**，PCG 图通过统一表面采样接口解耦地形实现 |

## 4. 无头 Editor Python + `DataValidation` 批量校验门禁

当 Agent 批量修改了 `DataTable`（或经 CSV 导入）、`DataAsset` 及关卡内 `UPCGComponent` 参数后，先跑引擎原生 `DataValidation` Commandlet，再跑下方 **Editor Python 无头契约脚本**（同时读取 5.8 PCG Profiling 预算、校验非零确定性 `Seed`、单轴包围盒上限与生成实例总数红线）：

```python
# Scripts/validate_pcg_and_content.py —— UnrealEditor-Cmd 无头批检 DataTable、PCG 种子与实例数上限
import json
import sys
import unreal

MAX_PCG_INSTANCES_PER_COMPONENT = 15000
MAX_PCG_EXTENT_CM = 100000.0  # 单块 PCG 组件单轴半宽上限 1 km，防止误设无限包围盒炸毁内存

def validate_datatables(errors: list[str]) -> None:
  registry = unreal.AssetRegistryHelpers.get_asset_registry()
  for data in registry.get_assets_by_path("/Game/Data", recursive=True):
    if str(data.asset_class_path.asset_name) != "DataTable":
      continue
    dt = data.get_asset()
    row_names = unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)
    if len(row_names) == 0:
      errors.append(f"[DataTable] {data.package_name} 没有任何数据行！")
      continue
    raw_json = unreal.DataTableFunctionLibrary.export_data_table_to_json_string(dt)
    for idx, row in enumerate(json.loads(raw_json)):
      if "MaxHP" in row and float(row["MaxHP"]) <= 0.0:
        errors.append(f"[DataTable] {data.package_name} 第 {idx} 行 MaxHP ({row['MaxHP']}) 必须 > 0！")

def validate_level_pcg(map_path: str, errors: list[str]) -> None:
  world = unreal.EditorLoadingAndSavingUtils.load_map(map_path)
  if not world:
    errors.append(f"[PCG] 无法加载测试关卡: {map_path}")
    return
  actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
  for actor in actor_sub.get_all_level_actors():
    for comp in actor.get_components_by_class(unreal.PCGComponent):
      if comp.get_editor_property("seed") == 0:
        errors.append(f"[PCG] {actor.get_actor_label()} 的 Seed 为 0，须显式设定非零确定性种子。")
      comp.generate_local(force=True)
      bounds = actor.get_actor_bounds(only_colliding_components=False)[1]
      if max(bounds.x, bounds.y, bounds.z) > MAX_PCG_EXTENT_CM:
        errors.append(f"[PCG] {actor.get_actor_label()} 生成包围盒半宽超限: {bounds}")
      ism_comps = actor.get_components_by_class(unreal.InstancedStaticMeshComponent)
      iskm_cls = getattr(unreal, "InstancedSkinnedMeshComponent", None)
      skinned_comps = actor.get_components_by_class(iskm_cls) if iskm_cls else []
      total_instances = sum(c.get_instance_count() for c in ism_comps)
      total_instances += sum(getattr(c, "get_instance_count", lambda: 0)() for c in skinned_comps)
      if total_instances > MAX_PCG_INSTANCES_PER_COMPONENT:
        errors.append(
            f"[PCG] {actor.get_actor_label()} 生成实例数 {total_instances} 超过上限 {MAX_PCG_INSTANCES_PER_COMPONENT}！")

def main() -> None:
  errors: list[str] = []
  validate_datatables(errors)
  validate_level_pcg("/Game/Maps/Lvl_CombatArena_01", errors)
  for err in errors:
    unreal.log_error(err)
  if errors:
    sys.exit(1)
  unreal.log("DataTable 行数值契约与 PCG 实例/包围盒预算无头校验全部通过。")

if __name__ == "__main__":
  main()
```

```bash
# 1. 运行 C++ IsDataValid 全库资产校验；2. 运行 Python 无头校验 DataTable 行数值与 PCG 种子/实例数上限
UnrealEditor-Cmd "<ProjectPath>/<Project>.uproject" \
  -run=DataValidation -Unattended -NullRHI -NOP4 -ValidateProjectSettings=false && \
UnrealEditor-Cmd "<ProjectPath>/<Project>.uproject" \
  -run=pythonscript -script="<ProjectPath>/Scripts/validate_pcg_and_content.py" \
  -Unattended -NullRHI -NOP4
```

| 交付验收门槛 | 无头与编辑器核查动作 | 典型 AI 失败反例 |
|---|---|---|
| **作者源零断链、零越界** | `-run=DataValidation` 返回退出码 `0` | 填了已删蓝图的软引用路径，或刷怪间隔填 `0.0` 导致单帧死循环刷爆内存 |
| **重跑 PCG 不冲毁手摆掩体** | 改大上游森林密度后点 `Generate`，检查 `PCG_Exclude_Combat` 门洞与战区 | 漏接 `Difference` 排除体积，重算后巨石直接堵死必经走廊 |
| **确定性实例预算受控** | Python 脚本校验非零 `Seed`、包围盒与 `ISM/ISKM` 总数通过 | 漏设 `Seed` 每次进关卡掩体位置漂移，或采样步长填小 10 倍生成百万实例卡死编辑器 |

**二改与回退铁律：** 调整单关波次难度时派生或复制新的 `UEncounterDataAsset`，改全局敌人基础移速时才动共享敌人定义；Agent 提交任何共享母版或 PCG Subgraph 修改前，必须先通过 `AssetRegistry.get_referencers()` 输出受影响的全部关卡清单。
