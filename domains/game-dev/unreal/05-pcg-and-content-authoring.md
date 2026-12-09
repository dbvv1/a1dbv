# 内容作者工具与 PCG 5.8：DataAsset、无损手改程序化与资产校验

**✅ 先把玩法与关卡配置收敛到带 `IsDataValid` 校验的 `UPrimaryDataAsset`／`DataTable`，用 Editor Utility Widget 或 Details 自定义补齐单位与一键预览；大面积地貌与遭遇散布采用 UE 5.8 `PCG` 框架，并利用 5.8 新增的“程序化结果之上无损手动微调”兼顾量产效率与关卡主理人手感。** 不要让 Agent 直接拼接二进制 `.uasset`，也不要为了做一张刷怪表先搭一套脱离引擎资产引用的外部 JSON 后台。Unity 对照见 [Unity 内容作者工具](../unity/05-content-authoring-tools.md)，定义与存档分离原则沿[数据驱动架构](../05-gameplay-architecture.md#4-数据驱动定义实例存档分开)。

本页基于 Epic 官方 UE 5.8 发布说明、PCG／Procedural Vegetation Editor（PVE）文档与 Data Validation API 整理；未在当前 Linux 容器运行 Unreal Editor，PCG 图求值耗时与 World Partition 流式边界须在目标工程实测。

## 1. 四类内容生产需求怎么选底座（UE 5.8）

UE 5.8 将内容作者工具链往前推了一大步：**PCG 框架**支持在保留上游程序化规则的同时对生成实例做无损手动编辑，并新增 `Array`／`Struct`／`Set`／`Map` 复杂属性类型；实验性 **Procedural Vegetation Editor（PVE）** 可在编辑器内直接生长带骨骼与动态风场数据的 **Nanite Foliage**；实验性 **Mesh Terrain** 则突破传统 2.5D 高度图限制支持悬崖倒挂与洞穴（原生对接 World Partition 与 OFPA）。

| 内容创作任务 | 推荐底座（UE 5.8） | 取舍与排雷边界 |
|---|---|---|
| 武器、技能、敌人、遭遇波次等结构化参数 | ✅ **`UPrimaryDataAsset`**（配 `UPROPERTY` 元数据 `ClampMin`／`Units`／`EditCondition` + **`DataValidation` 插件**） | 原生支持 Asset Manager 异步按需加载与强类型软引用（`TSoftObjectPtr`）；纯扁平千行数值表再配 `UDataTable` / Luban |
| 森林、废墟、道路沿线散点、建筑街区生成与局部精修 | ✅ **UE 5.8 `PCG Framework`**（Spline／Surface Sampler + 5.8 程序化结果上层手动微调） | 用确定性 Seed 与规则图铺底，关键战斗掩体和视线转折直接在生成结果上手调，调上游参数不冲掉手改意图 |
| 单人项目缺高质量可交互植被，需适配 Nanite 与风场 | 🧪 **UE 5.8 `Procedural Vegetation Editor`（PVE，Experimental）** | 可直接烘焙出带骨骼形变与 `Dynamic Wind` 兼容数据的完整 Nanite 植被或普通静态网格；注意其内部手动修枝属于烘焙前破坏性操作，须保留源 PVE 图 |
| 含悬崖探出部、浮空岛、穿山隧道的大尺度 3D 地形 | 👀 **UE 5.8 `Mesh Terrain`（Experimental）** | 真 3D 网格地形，支持非破坏性修改器、PCG 互操作与 OFPA 协作；但标为实验性，近期要正式发行的保守项目仍以成熟 Landscape＋岩石静态网格拼装为主 |
| 让 AI Agent 批量创建或检查编辑器资产 | 🧪 **Editor Python（`unreal` 模块）** 或 5.8.1+ **Unreal MCP 指定 Toolset**（配合 **5.8 Sandboxes** 隔离试错） | 批量脚本确定性远高于每次走大模型对话点按钮；探索性大改先放进 5.8 Sandbox，验收合格再合回主内容目录 |

**依据**：[Unreal Engine 5.8 发布公告（2026-06-23）](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available)、[Procedural Vegetation Editor 官方文档](https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine)、[UE Data Validation 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine)、[Unreal MCP 工具集文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor)；核实截至 2026-12-08。

## 2. 首版可交付作者链：定义、空间锚点与自动防呆

**好的作者工具把“不会填错”写进资产契约，让人类设计师调体验、让 Agent 跑批量校验。** 以一场区域遭遇（Encounter）为例，将静态定义、关卡空间体积与运行时状态彻底拆开：

```mermaid
flowchart LR
  Def["UPrimaryDataAsset：遭遇波次与敌人软引用"] --> Val["IsDataValid：空引用 / 负刷怪间隔 / 预算上限阻断"]
  Space["关卡 Actor + PCG Volume：掩体散布与手动微调保留区"] --> Val
  Val -->|"Editor 保存时 & CI 无头 Commandlet"| Play["PIE 一键跳关刷怪预览 / 对比两套配置"]
```

在 C++ 中为内容基类直接实现 `IsDataValid`（需在 `.uplugin`／`.uproject` 启用引擎内置 `DataValidation` 插件），无论是人在编辑器按保存，还是 Agent 通过 Python／CLI 批量改完资产，非法数值和断链软引用都会立即报错阻断：

```cpp
// EncounterDataAsset.h —— 带单位声明与原生保存校验的作者源契约
UCLASS(BlueprintType)
class UEncounterDataAsset : public UPrimaryDataAsset {
  GENERATED_BODY()
public:
  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Wave", meta=(ClampMin="0.1", Units="s"))
  float SpawnIntervalSeconds = 1.5f;

  UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Wave")
  TArray<TSoftClassPtr<ACharacter>> EnemyClasses;

#if WITH_EDITOR
  virtual EDataValidationResult IsDataValid(FDataValidationContext& Context) const override {
    EDataValidationResult Result = Super::IsDataValid(Context);
    if (EnemyClasses.IsEmpty()) {
      Context.AddError(FText::FromString(TEXT("遭遇配置至少需要包含 1 类敌人引用。")));
      return EDataValidationResult::Invalid;
    }
    for (int32 i = 0; i < EnemyClasses.Num(); ++i) {
      if (EnemyClasses[i].IsNull()) {
        Context.AddError(FText::Format(
          FText::FromString(TEXT("EnemyClasses[{0}] 存在空软引用，请指定有效角色类。")), i));
        Result = EDataValidationResult::Invalid;
      }
    }
    return Result;
  }
#endif
};
```

## 3. 让 Agent 用命令行批量验资产，不盲改二进制

当 Agent 通过 Editor Python 或配置导入脚本批量更新了一批 `DataAsset`、`DataTable` 或 PCG 参数资产后，直接在 CI 或终端执行官方 `DataValidation` Commandlet，即可在无界面下对全目录资产跑完 `IsDataValid` 规则并拿到非零失败退出码：

```bash
# 无头批量运行引擎 DataValidation，拦截任何断链软引用或越界参数资产
UnrealEditor-Cmd "<ProjectPath>/<Project>.uproject" \
  -run=DataValidation \
  -Unattended -NullRHI -NOP4 \
  -ValidateProjectSettings=false
```

**二改与回退铁律：**
1. **PCG 确定性与禁区隔离**：程序化散布的树木／碎石必须用关卡内的战斗区域 Tag／Spline Volume 做显式排除（Exclusion），绝不能让上游重算把石头刷进玩家必经掩体或开门净空区（与 [Web 3D 地貌净空退让](../09-web-rendering-and-pipelines.md#webgpu-tsl-production-lessons) 同一原则）。
2. **复制新资产 vs 改共享母版**：调整单关难度时复制或派生新的 `EncounterDataAsset`，改全局敌人移速时才动共享敌人定义；Agent 提交批量资产修改前，必须先用 `AssetRegistry.get_referencers()` 输出受影响关卡清单。
