# Chaos 物理交互与机关：Physics Handle、碰撞通道与异步步边界

**✅ 普通屏幕的 3D 拾取、搬运、投掷与推门／拉抽屉机关，在 Unreal 5.8 默认采用原生 `UPhysicsHandleComponent` ＋ `UPhysicsConstraintComponent` ＋ `DefaultEngine.ini` 显式声明的独立碰撞通道（Trace／Object Channel），确保每帧只有一个驱动源向 Chaos 刚体写目标。** 仅做背包检视或纯视觉持握时切换显式运动学挂载，不为一只木箱引入整套布娃娃或复杂网络物理同步。Unity 对照见 [Unity 物理交互](../unity/06-physics-interaction.md)，角色胶囊移动碰撞沿[角色运动模块](../04-client-modules.md#3d-角色运动先选想要的控制再选碰撞求解方式)。

本页整理自 Epic 官方 Chaos 物理组件、碰撞过滤、异步物理步（Async Physics Tick）与 Chaos Destruction／Dataflow 5.8 文档；未在容器内运行 PIE 物理模拟，弹簧刚度、阻尼与高速防穿模（CCD）阈值须结合具体道具质量在工程内实测标定。

## 1. 方案选型：按玩家能感知的接触承诺定组件

| 玩法交互场景 | UE 5.8 推荐做法 | 常见误用与防坑边界 |
|---|---|---|
| 拾取轻／重箱子，搬运时会被门框和墙壁自然挡住，可压下重力踏板 | ✅ **`UPhysicsHandleComponent`**（抓取命中骨骼／刚体，每帧更新 `SetTargetLocationAndRotation`） | 严禁用 `AttachToComponent` 强绑摄像机再每帧 `SetActorLocation(bSweep=false)`，否则箱子直接穿墙且丢失质量阻力感 |
| 铰链门（带限位角度与回弹阻力）、单轴滑轨抽屉、拉杆机关 | ✅ **`UPhysicsConstraintComponent`**（锁死其余自由度，仅开放单一 Angular Swing／Twist 或 Linear 轴并配 Motor／软限位） | 门扇不要靠 Tick 手写插值硬转碰撞盒，否则会把贴门站立的角色挤进墙体内部 |
| 阅读信件、端详钥匙、纯武器切枪展示（不要求推撞世界） | ✅ 显式退出物理模拟，挂载到检视锚点并暂关世界碰撞；放回时做一次 `SweepSingleByChannel` 找合法落点 | 不能在墙体内直接恢复 `SetSimulatePhysics(true)`，否则 Chaos 解穿透会把物体高速弹飞 |
| 高速投掷物或重物砸碎易碎掩体 | 🧪 投掷期对小体积高速刚体按需开 **`bUseCCD = true`**；破碎资产用 UE 5.8 已正式转正（Production-Ready）的 **Dataflow** 制作 **Chaos Geometry Collection** | 全场碎块常驻模拟会拖垮低配 CPU；必须设休眠阈值、碎块定时清理与小碎块忽略角色碰撞 |
| 开启了 **Async Physics Tick** 的工程自定义力场／浮力／载具物理 | 👀 重写 **`UActorComponent::AsyncPhysicsTickComponent(float DeltaTime, float SimTime)`** 在物理步推进，严禁在普通 `Actor::Tick` 混写刚体状态 | 游戏线程与异步物理步帧率解耦后，跨线程乱调同步 Transform API 会造成高频抖动或竞态异常 |

**依据**：[UE Physics Components 官方文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-components-in-unreal-engine)、[Collision Filtering 说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine)、[UActorComponent::AsyncPhysicsTickComponent 5.8 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UActorComponent/AsyncPhysicsTickComponent?lang=en-US)、[UE 5.8 发布公告（Dataflow Production-Ready & CVD）](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available)；核实截至 2026-12-08。

## 2. 碰撞通道与 Profile 代码化契约（防 AI 乱改 `ECR_Overlap` 穿墙掉出地图）

**AI 修“搬箱子卡门框”或“子弹打不到人”时，最危险的偷懒动作是把碰撞 Preset 对 `WorldStatic` 改成 `ECR_Overlap`，导致道具或角色直接穿透地板掉进虚空。** 必须在 `Config/DefaultEngine.ini` 固定声明自定义通道与 Profile，在 C++ 用语义宏封装 `ECC_GameTraceChannel*`，并用无头 Automation Test 锁死核心阻塞矩阵：

```ini
; Config/DefaultEngine.ini —— 显式固化 WeaponTrace / Interactable / Projectile 通道与 Profile
[/Script/Engine.CollisionProfile]
+DefaultChannelResponses=(Channel=ECC_GameTraceChannel1,Name="WeaponTrace",DefaultResponse=ECR_Ignore,bTraceType=True,bStaticObject=False)
+DefaultChannelResponses=(Channel=ECC_GameTraceChannel2,Name="Interactable",DefaultResponse=ECR_Ignore,bTraceType=True,bStaticObject=False)
+DefaultChannelResponses=(Channel=ECC_GameTraceChannel3,Name="Projectile",DefaultResponse=ECR_Block,bTraceType=False,bStaticObject=False)
+Profiles=(Name="InteractableProp",CollisionEnabled=QueryAndPhysics,ObjectTypeName="PhysicsBody",CustomResponses=((Channel="WeaponTrace",Response=ECR_Block),(Channel="Interactable",Response=ECR_Block),(Channel="Camera",Response=ECR_Ignore)),HelpMessage="可抓取物理道具：必须阻挡静态世界与交互射线，忽略相机弹簧臂推拉",bCanModify=True)
+Profiles=(Name="ProjectileBody",CollisionEnabled=QueryOnly,ObjectTypeName="Projectile",CustomResponses=((Channel="Interactable",Response=ECR_Ignore),(Channel="Camera",Response=ECR_Ignore)),HelpMessage="实体投射物碰撞预设",bCanModify=True)
+EditProfiles=(Name="WorldStatic",CustomResponses=((Channel="WeaponTrace",Response=ECR_Block),(Channel="Interactable",Response=ECR_Block),(Channel="Projectile",Response=ECR_Block)))
+EditProfiles=(Name="Trigger",CustomResponses=((Channel="WeaponTrace",Response=ECR_Ignore),(Channel="Interactable",Response=ECR_Ignore),(Channel="Projectile",Response=ECR_Ignore)))
```

```cpp
// Source/MyGame/Physics/GameCollisionChannels.h —— 严禁业务代码散落裸写 ECC_GameTraceChannel1..3
#pragma once
#include "Engine/EngineTypes.h"

#define ECC_WeaponTrace   ECC_GameTraceChannel1
#define ECC_Interactable  ECC_GameTraceChannel2
#define ECC_Projectile    ECC_GameTraceChannel3

namespace GameCollisionProfiles {
  inline const FName InteractableProp(TEXT("InteractableProp"));
  inline const FName ProjectileBody(TEXT("ProjectileBody"));
}
```

```cpp
// Source/MyGameTests/CollisionMatrixContractTest.cpp —— 启动/CI 自检碰撞矩阵，拦截穿地与隔墙吸物回归
#include "Misc/AutomationTest.h"
#include "Engine/CollisionProfile.h"
#include "Physics/GameCollisionChannels.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FCollisionMatrixContractTest,
    "Project.Physics.CollisionMatrixContract",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FCollisionMatrixContractTest::RunTest(const FString& Parameters) {
  const UCollisionProfile* CollisionMgr = UCollisionProfile::Get();
  if (!TestNotNull(TEXT("UCollisionProfile 单例必须可用"), CollisionMgr)) return false;

  // 1. 严防穿墙穿地：Pawn 与 InteractableProp 对 WorldStatic / WorldDynamic 必须保持 ECR_Block
  for (const FName ProfileName : {FName("Pawn"), GameCollisionProfiles::InteractableProp}) {
    FCollisionResponseTemplate Tmpl;
    if (!TestTrue(*FString::Printf(TEXT("碰撞 Profile [%s] 必须存在"), *ProfileName.ToString()),
                  CollisionMgr->GetProfileTemplate(ProfileName, Tmpl))) {
      continue;
    }
    TestTrue(TEXT("必须开启物理或查询碰撞"), Tmpl.CollisionEnabled != ECollisionEnabled::NoCollision);
    TestEqual(TEXT("对 WorldStatic 必须为 Block（防掉出地图）"),
              Tmpl.ResponseToChannels.GetResponse(ECC_WorldStatic), ECR_Block);
    TestEqual(TEXT("对 WorldDynamic 必须为 Block"),
              Tmpl.ResponseToChannels.GetResponse(ECC_WorldDynamic), ECR_Block);
  }

  // 2. 防隔墙吸物与防空气墙挡枪线：核实 WorldStatic、InteractableProp 与 Trigger 响应关系
  FCollisionResponseTemplate StaticTmpl, PropTmpl, TriggerTmpl;
  if (CollisionMgr->GetProfileTemplate(FName("WorldStatic"), StaticTmpl) &&
      CollisionMgr->GetProfileTemplate(GameCollisionProfiles::InteractableProp, PropTmpl)) {
    TestEqual(TEXT("实墙必须阻挡交互射线（防穿墙拾取）"),
              StaticTmpl.ResponseToChannels.GetResponse(ECC_Interactable), ECR_Block);
    TestEqual(TEXT("可交互道具必须响应交互射线"),
              PropTmpl.ResponseToChannels.GetResponse(ECC_Interactable), ECR_Block);
    TestEqual(TEXT("可交互道具不得顶偏第三人称相机弹簧臂"),
              PropTmpl.ResponseToChannels.GetResponse(ECC_Camera), ECR_Ignore);
  }
  if (CollisionMgr->GetProfileTemplate(FName("Trigger"), TriggerTmpl)) {
    TestEqual(TEXT("Trigger 不得阻挡武器射线"),
              TriggerTmpl.ResponseToChannels.GetResponse(ECC_WeaponTrace), ECR_Ignore);
    TestEqual(TEXT("Trigger 不得阻挡投射物"),
              TriggerTmpl.ResponseToChannels.GetResponse(ECC_Projectile), ECR_Ignore);
  }
  return !HasAnyErrors();
}
```

## 3. 首版单一写者拾取管线与两个必防的经典物理 Bug

**90% 的 AI 生成物理拾取代码都会踩中两个经典漏洞：① 隔着玻璃或薄墙把房间里的箱子吸出来；② 玩家低头抓起脚下木箱直接把自己“踩着箱子飞上天”（Prop Surfing Bug）。** 首版接线必须把视线遮挡过滤、脚底基底排斥与卡门超距脱手写进同一条状态合同：

```mermaid
flowchart LR
  Trace["1. 相机 ECC_Interactable 单通道射线（墙体与道具同为 Block）"] --> Filter["2. 校验实现交互接口、质量上限且 HitComp != Character->GetMovementBase()"]
  Filter --> Grab["3. GrabComponentAtLocationWithRotation + MoveIgnoreActors 屏蔽自举抬升"]
  Grab --> Drive["4. 单一写者更新 TargetLocation（实测偏差 > MaxHoldSeparationCm 自动脱手）"]
  Drive --> Release["5. ReleaseComponent：确认脱离玩家胶囊重叠后还原碰撞与阻尼，按需施单次投掷冲量"]
```

```cpp
// PropGrabComponent.cpp —— 防穿墙、防踩箱升天与卡门超距优雅脱手核心契约
void UPropGrabComponent::TryGrabFromCamera(const FVector& CamLoc, const FVector& CamDir) {
  FCollisionQueryParams Params(SCENE_QUERY_STAT(InteractTrace), false, GetOwner());
  FHitResult Hit;
  // 墙体与 InteractableProp 对 ECC_Interactable 均返回 Block：若中间隔墙，首段命中是墙而非墙后箱子
  if (!GetWorld()->LineTraceSingleByChannel(Hit, CamLoc, CamLoc + CamDir * GrabRangeCm, ECC_Interactable, Params)) {
    return;
  }
  UPrimitiveComponent* HitComp = Hit.GetComponent();
  if (!IsValid(HitComp) || !HitComp->IsSimulatingPhysics()) return;

  ACharacter* OwnerChar = Cast<ACharacter>(GetOwner());
  if (OwnerChar && OwnerChar->GetMovementBase() == HitComp) return; // 铁律 1：禁止抓起脚下正在站立的支撑物
  if (HitComp->GetMass() > MaxGrabbableMassKg) return;

  if (OwnerChar && IsValid(Hit.GetActor())) {
    OwnerChar->MoveIgnoreActors.AddUnique(Hit.GetActor()); // 铁律 2：持有期屏蔽胶囊推顶循环
  }
  HitComp->WakeAllRigidBodies();
  PhysicsHandle->GrabComponentAtLocationWithRotation(
      HitComp, NAME_None, Hit.ImpactPoint, HitComp->GetComponentRotation());
  HeldComponent = HitComp;
}

void UPropGrabComponent::TickHandle(const FVector& GoalLocation, const FRotator& GoalRotation) {
  if (!HeldComponent.IsValid()) return;
  // 铁律 3：被门框或转角挡住超距时立刻脱手，严禁调用 SetWorldLocation 硬拽或累积巨额弹簧弹射力
  if (FVector::DistSquared(GoalLocation, HeldComponent->GetComponentLocation()) >
      FMath::Square(MaxHoldSeparationCm)) {
    ReleaseHeld(FVector::ZeroVector);
    return;
  }
  PhysicsHandle->SetTargetLocationAndRotation(GoalLocation, GoalRotation);
}
```

## 4. Chaos `Async Physics Tick` 时序边界、`UPhysicalMaterial` 解耦与破碎预算

当工程开启异步物理步或加入材质化碰撞音画反馈、易碎掩体时，必须守住以下三条 Chaos 底层契约：

```mermaid
sequenceDiagram
  participant GT as "Game Thread (可变渲染帧 Tick)"
  participant Ext as "GT External Physics Scene (已提交快照)"
  participant PT as "Chaos Physics Thread (固定步 AsyncPhysicsTick)"
  GT->>Ext: SweepSingleByChannel / LineTrace (带 bReturnPhysicalMaterial=true)
  Ext-->>GT: 返回最近一次已提交刚体位置与 EPhysicalSurface（线程安全）
  GT->>PT: 封送控制意图快照（油门 / 磁力锚点 / 目标力参数）
  PT->>PT: AsyncPhysicsTickComponent(DeltaTime, SimTime) 固定步长施力与碰撞求解
  PT->>Ext: 步进结束写回刚体状态并供渲染帧插值
```

1. **Chaos 异步物理步（`bTickPhysicsAsync`）与主线程 `SweepSingleByChannel` 的时序边界**：
   - 开启 Project Settings → Physics → **Tick Physics Async** 后，Chaos 按固定 `AsyncFixedTimeStepSize`（如 `1/60s` 或 `1/120s`）在后台推进；主线程 `Actor::Tick` 里调 `SweepSingleByChannel` 访问的是 **Game Thread 外部物理快照**，虽不会数据竞态崩溃，但与后台求解器存在最多一个物理步的相位差。
   - 自定义悬浮载具、磁力轨道或恒力场组件必须调用 `SetAsyncPhysicsTickEnabled(true)`，并在 **`AsyncPhysicsTickComponent(float DeltaTime, float SimTime)`** 内按固定步长向刚体施力（注意传 `bAccelChange` 或按固定 `DeltaTime` 积分，绝不在变帧率 `TickComponent` 里混调 `SetWorldLocation`）：

```cpp
// HoverForceComponent.cpp —— Async Physics Tick 下的固定步施力 + PhysicalMaterial 表面查表契约
#include "HoverForceComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicalMaterials/PhysicalMaterial.h"

void UHoverForceComponent::BeginPlay() {
  Super::BeginPlay();
  SetAsyncPhysicsTickEnabled(true); // 注册进入固定步物理调度回调
}

void UHoverForceComponent::AsyncPhysicsTickComponent(float DeltaTime, float SimTime) {
  Super::AsyncPhysicsTickComponent(DeltaTime, SimTime);
  if (!IsValid(TargetPrimitive) || !TargetPrimitive->IsSimulatingPhysics()) return;

  // 在固定物理步内通过 BodyInstance 施力（内部安全转发至 Chaos RigidBody Handle），消除高低帧率弹跳差异
  if (FBodyInstance* BodyInst = TargetPrimitive->GetBodyInstance()) {
    const FVector DampedForce = CachedGoalForce - BodyInst->GetUnrealWorldVelocity() * LinearDampingCoeff;
    BodyInst->AddForce(DampedForce, /*bAllowSubstepping=*/false, /*bAccelChange=*/false);
  }
}

EPhysicalSurface UHoverForceComponent::QuerySurfaceForImpactFX(
    const FVector& Start, const FVector& End, FHitResult& OutHit) const {
  FCollisionQueryParams Params(SCENE_QUERY_STAT(SurfaceFeedbackTrace), /*bTraceComplex=*/false, GetOwner());
  Params.bReturnPhysicalMaterial = true; // 漏设此标志将永远拿不到自定义 UPhysicalMaterial！
  if (GetWorld()->SweepSingleByChannel(
          OutHit, Start, End, FQuat::Identity, ECC_WeaponTrace, FCollisionShape::MakeSphere(4.0f), Params)) {
    return UGameplayStatics::DetermineSurfaceType(OutHit); // 交由 DataAsset 按 Wood/Metal/Glass 映射音效与贴花
  }
  return SurfaceType_Default;
}
```

2. **`UPhysicalMaterial` 表面类型驱动脚步／弹孔／撞击音的数据表解耦**：
   - 严禁在武器、角色脚步或箱子碰撞回调里硬编码 `if (Actor->ActorHasTag("Wood"))`！统一在 `Project Settings -> Physics -> Physical Surfaces` 登记 `Wood`、`Metal`、`Glass`、`Water`，通过 `UGameplayStatics::DetermineSurfaceType(Hit)` 查一张 `USurfaceFeedbackDataAsset`（映射 `EPhysicalSurface` 到 MetaSound、Niagara、贴花材质与 `MakeNoise` AI 听觉半径）。刚体 `OnComponentHit` 另加 `NormalImpulse.Size() > MinImpactImpulse` 与 `0.08 s` 节流冷却，防止木箱贴地微颤每帧狂播撞击声。
3. **Chaos Destruction `UGeometryCollectionComponent` 休眠与碎块上限预算**：
   - 易碎掩体与瓷瓶用 UE 5.8 Production-Ready 的 **Dataflow** 离线切分层级簇（Cluster），并在组件与资产侧锁死三道护栏：
   - **末级小碎块剥离玩法阻挡**：对体积/质量低于阈值的细碎块关闭对 `ECC_Pawn` 和 `ECC_WeaponTrace` 的 `Block`（`SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore)`，仅保留对 `WorldStatic` 地面的短暂承托），杜绝满地碎瓦片卡死玩家移动胶囊或挡掉子弹；
   - **激进休眠与定时渐隐回收**：调高碎块 `LinearSleepingThreshold`／`AngularSleepingThreshold`，启用 `bEnableAbandonAfterLevel` 或 `RemovalTimer`（落地静止 `2–4 s` 后下沉缩没回收）；非交互过场坍塌改用 UE 5.8 强化的 **Chaos Caching** 烘焙回放，实机用 **Chaos Visual Debugger（CVD）** 与 `stat Chaos` 监控同屏活跃刚体峰值。

## 5. 交给 AI 的二改任务与验收清单

- **首版测试房**：在同一关卡摆齐 `5 kg` 轻木箱、`60 kg` 重铁箱（限推或低插值搬运）、`0°–95°` 限位铰链门、单轴抽屉与需 `40 kg+` 压住并经 `0.15 s` 防抖才开门的重力踏板。
- **二改压力测试**：增加“易碎瓷瓶（法向碰撞冲量超阈值才触发破碎与 AI 声音警报，轻放桌面不碎）”与“存读档幂等恢复（读档后踏板上的重箱静置原位保持门开启，首帧不因悬空掉落误震碎旁边瓷瓶）”。

```bash
# 提交物理通道或交互代码后，无头运行碰撞矩阵契约测试，阻断任何 ECR_Overlap 穿地/隔墙吸物回归
UnrealEditor-Cmd "<ProjectPath>/<Project>.uproject" \
  -NullRHI -Unattended -NOP4 -NoSplash \
  -ExecCmds="Automation RunTests Project.Physics.CollisionMatrixContract; Quit" \
  -TestExit="Automation Test Queue Empty"
```

| 验收项 | 检查方法 | 常见 AI 假完成模式 |
|---|---|---|
| 碰撞矩阵与隔墙防吸 | 跑 `Project.Physics` 自动化测试；隔薄墙与关闭玻璃窗对准室内箱子按拾取 | 为修卡墙把 `WorldStatic` 改成 `Overlap`；或只用 `SphereOverlapActors` 搜半径忽略墙体遮挡 |
| 贴墙旋转与顶角释放不穿模 | 把长条木箱怼进墙角快速甩鼠标转身并松手 | 用 `SetActorLocation` 兜底“跟不上就瞬移过来”，把箱子直接塞进墙外虚空 |
| 脚下自举与贴门挤压安全 | 跳上箱子低头狂按拾取；站在铰链门挥动路径上开关门 | 漏检 `GetMovementBase()` 与 `MoveIgnoreActors` 导致踩箱升天，或 Tick 硬转门扇把人挤穿墙 |
| 异步步稳定、破碎预算与读档休眠 | 锁 30fps / 120fps 对比力场稳定性；打碎 5 个掩体并存读档看 `stat Chaos` 与 CVD | 在渲染 `Tick` 混写异步刚体造成抽搐；碎渣永不休眠；读档首帧残余速度未清零导致重砸误触警报 |
