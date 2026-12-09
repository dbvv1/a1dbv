# 角色动画与运动运行时：从 ABP、Chooser＋Pose Search 到 Mover 边界

**✅ 已有 Unreal 5 项目，默认保留 `UCharacterMovementComponent`（CMC）＋精简 C++ 基类 Animation Blueprint（ABP）状态机＋AnimMontage／Layered Blend Per Bone；需要近景高密度起停转身且已有成套动捕库时，再在 UE 5.8 评估 `Chooser + Pose Search`（GASP 5.8 架构）。** 角色胶囊的位置与网络预测继续由移动组件裁决，动画蓝图只消费游戏线程提取的只读快照与蒙太奇事件，不让多个系统同时争抢 Actor Transform。资产生产、重定向与骨架规范沿[动画制作链](../assets/animation.md)，Unity 对照见 [Unity 动画运行时](../unity/04-animation-runtime.md)，技能结算所有权沿[战斗模块](../05-gameplay-architecture.md#7-战斗与技能先统一结算再决定-gas)。

本页基于 Epic 官方 UE 5.8（含 `5.8.1`–`5.8.4` Hotfix）文档、GASP 5.8 更新说明与公开论坛答复整理工程接入契约；未在无显卡容器内启动 Unreal Editor，根运动手感、IK 接触与目标设备帧耗须在本地工程 PIE 与打包版实测。

## 1. 先按镜头与动作库规模选底座，不为追新拆掉稳定 CMC

**单人或小团队的第一优先级是“操控响应清楚、出手与受击可读”，而不是把第三人称写实样例整包搬进项目。** UE 5.8 在角色动画线上的核心变化是：[Game Animation Sample Project（GASP）5.8 更新](https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8)将 **`UChooserTable` 与内部多个 `UPoseSearchDatabase`、Blend Space、Blend Stack 深度合一**，新增多角色交互 `Pose Search Interaction Assets` 与主动物理布娃娃 `Physics Control Component`，并将 **Control Rig Physics** 推进至 Beta（同步引入运行时提速 5 倍的粒子求解器 **Control Rig Dynamics**）；与此同时，新一代移动框架 **Mover** 仍处于 API 演进期。

| 当前需求与项目阶段 | 推荐底座与接入起点 | 适用边界与何时不用 |
|---|---|---|
| 常规独立动作／射击／俯视角，动作集可控（10–40 条核心片段） | ✅ **`CMC` + C++ 基类 ABP 状态机 + Blend Space + Montage**（上身瞄准／换弹用 `Layered Blend Per Bone` + `AimOffset`） | 状态跳线随武器／姿态指数膨胀前都够用；逻辑直观、网络预测与回滚成熟 |
| 近景第三人称角色，已有充沛起停、急转、斜坡动捕库 | 🧪 **UE 5.8 `UChooserTable`（内嵌 `Pose Match Column`／多 `UPoseSearchDatabase`）+ `Blend Stack`** | 搜索不会凭空造出缺失的后退或负重步态；注意 5.8.0 软引用列已知问题（`UE-364299`）与 5.8.2 `FAnimNode_BlendStack_Standalone::UpdateSample` 越界修复，接入须锁定 **UE 5.8.4+** |
| 跨越掩体、处决、近战吸附需要把固定动作对齐世界目标 | ✅ **`Motion Warping` 插件**（在 Montage 窗口内动态缩放／旋转根位移对齐 Warp Target） | 目标超出合理距离／高差或胶囊扫掠受阻时必须切换动作或拒绝触发，不能靠无限拉伸步幅硬贴 |
| 受击局部物理晃动、装备挂件惯性或主动布娃娃恢复 | 🧪 **UE 5.8 `Control Rig Dynamics`（运行时轻量次级摆动）／`Control Rig Physics`（Beta）+ `Physics Control`** | 仅用于局部次级物理表现或受控倒地起身过渡，常规移动期的主胶囊碰撞与权威位置仍归移动组件 |
| 新建早期原型，想摆脱 CMC 刚性人类假设（如非人形／多重力载具） | 👀 **`Mover`（Experimental / Beta 演进中）** | Epic 官方明确 Mover 仍有 API 变动、仅建议早期新项目评估；**已有稳定 CMC＋联网预测的项目切勿把动画升级与换 Mover 捆绑推进** |

**样本许可红线（先核再碰）：** GASP 在 Fab 上的商品页明确标注 **`Allows usage with AI: No`**，且资产许可仅限在 Unreal Engine 项目内使用。可以用官方文档与公开架构理解 `Chooser + Pose Search` 的接线关系，**不要把 GASP 资产拆给外部生成模型训练或跨引擎搬运**。

**依据**：[GASP UE 5.8 官方技术博客（2026-08-12）](https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8)、[UE 5.8 发布公告](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available)、[UE 5.8.2 / 5.8.4 Hotfix 说明](https://forums.unrealengine.com/t/5-8-2-hotfix-released/2746335)、[Motion Matching 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/motion-matching-in-unreal-engine)、[Motion Warping 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/motion-warping-in-unreal-engine)、[Epic 关于 Mover 路线图的官方答复（2026-08-25）](https://forums.unrealengine.com/t/any-roadmap-updates-on-mover/2833898)；核实截至 2026-12-08。

## 2. 首版线程安全接线：主线程算快照，工作线程求姿态

**不要在 AnimGraph 或 `BlueprintUpdateAnimation` 里每帧跨对象链式 `Cast` 查玩法组件。** UE5 动画性能与可维护性的第一准则是把“游戏线程读取移动／玩法状态”与“工作线程纯数据求值”彻底分开（启用 `bUseMultiThreadedAnimationUpdate = true` 与 `Property Access`），保证同屏多单位时动画求值能跑在 Worker Thread 上而不触发跨线程 `UObject` 竞态崩溃。

```mermaid
flowchart LR
  Input["Enhanced Input / AI 状态"] --> CMC["CMC 速度 / 加速度 / 接地 / 转向求解"]
  Input --> Combat["玩法资格 / GameplayTag / Montage 触发"]
  CMC --> Snap["游戏线程快照结构体（局部速度 / 坡度 / 瞄准角 / 姿态 Tag）"]
  Combat --> Snap
  Snap -->|"NativeThreadSafeUpdateAnimation"| Eval["工作线程求值：状态机 或 Chooser + Pose Search"]
  Eval --> Layer["分层合成：UpperBody Montage + AimOffset"]
  Layer --> Rig["接触修正：Control Rig Foot IK / Hand IK / Dynamics"]
  Rig --> Out["最终骨骼姿态（仅驱动音频 / Niagara 表现通知）"]
```

下面给出可直接作为项目动画基类的 **UE 5.8 C++ 线程安全 `UAnimInstance` 头文件与实现契约**。AI 扩写字段时只需往 `FLocomotionAnimSnapshot` 结构体加纯值类型，严禁把 `ACharacter*` 或 `UCharacterMovementComponent*` 带进 `NativeThreadSafeUpdateAnimation`：

```cpp
// MyCharacterAnimInstance.h —— 游戏线程快照提取与工作线程纯数学求解分离契约
#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "GameplayTagContainer.h"
#include "MyCharacterAnimInstance.generated.h"

class ACharacter;
class UCharacterMovementComponent;

USTRUCT(BlueprintType)
struct FLocomotionAnimSnapshot {
  GENERATED_BODY()
  UPROPERTY(BlueprintReadOnly, Category = "Snapshot") FVector WorldVelocity = FVector::ZeroVector;
  UPROPERTY(BlueprintReadOnly, Category = "Snapshot") FVector CurrentAcceleration = FVector::ZeroVector;
  UPROPERTY(BlueprintReadOnly, Category = "Snapshot") FRotator ActorRotation = FRotator::ZeroRotator;
  UPROPERTY(BlueprintReadOnly, Category = "Snapshot") FRotator BaseAimRotation = FRotator::ZeroRotator;
  UPROPERTY(BlueprintReadOnly, Category = "Snapshot") FGameplayTag StanceTag;
  UPROPERTY(BlueprintReadOnly, Category = "Snapshot") bool bIsFalling = false;
  UPROPERTY(BlueprintReadOnly, Category = "Snapshot") bool bIsAiming = false;
};

UCLASS(Abstract, Blueprintable)
class MYGAME_API UMyCharacterAnimInstance : public UAnimInstance {
  GENERATED_BODY()
public:
  UMyCharacterAnimInstance();
  virtual void NativeInitializeAnimation() override;
  virtual void NativeUpdateAnimation(float DeltaSeconds) override;
  virtual void NativeThreadSafeUpdateAnimation(float DeltaSeconds) override;

protected:
  UPROPERTY(Transient) TObjectPtr<ACharacter> CachedCharacter = nullptr;
  UPROPERTY(Transient) TObjectPtr<UCharacterMovementComponent> CachedMovement = nullptr;

  // Game Thread 写入 -> Worker Thread 只读消费的值快照
  UPROPERTY(BlueprintReadOnly, Category = "Locomotion|Snapshot") FLocomotionAnimSnapshot Snapshot;

  // Worker Thread 产出的 AnimGraph / Chooser / Property Access 绑定参数
  UPROPERTY(BlueprintReadOnly, Category = "Locomotion|Derived") float GroundSpeed = 0.0f;
  UPROPERTY(BlueprintReadOnly, Category = "Locomotion|Derived") float LocomotionAngle = 0.0f;
  UPROPERTY(BlueprintReadOnly, Category = "Locomotion|Derived") float AimPitch = 0.0f;
  UPROPERTY(BlueprintReadOnly, Category = "Locomotion|Derived") float AimYaw = 0.0f;
  UPROPERTY(BlueprintReadOnly, Category = "Locomotion|Derived") bool bShouldMove = false;
};
```

```cpp
// MyCharacterAnimInstance.cpp
#include "MyCharacterAnimInstance.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/KismetMathLibrary.h"

UMyCharacterAnimInstance::UMyCharacterAnimInstance() {
  bUseMultiThreadedAnimationUpdate = true; // 强制开启多线程求值检查
}

void UMyCharacterAnimInstance::NativeInitializeAnimation() {
  Super::NativeInitializeAnimation();
  CachedCharacter = Cast<ACharacter>(TryGetPawnOwner());
  CachedMovement = CachedCharacter ? CachedCharacter->GetCharacterMovement() : nullptr;
}

void UMyCharacterAnimInstance::NativeUpdateAnimation(float DeltaSeconds) {
  Super::NativeUpdateAnimation(DeltaSeconds);
  if (!IsValid(CachedCharacter)) {
    CachedCharacter = Cast<ACharacter>(TryGetPawnOwner());
    CachedMovement = CachedCharacter ? CachedCharacter->GetCharacterMovement() : nullptr;
  }
  if (!IsValid(CachedCharacter) || !IsValid(CachedMovement)) return;

  // 【仅限主线程】一次性拷贝值快照，不在工作线程解引用任何外部 UObject
  Snapshot.WorldVelocity = CachedCharacter->GetVelocity();
  Snapshot.CurrentAcceleration = CachedMovement->GetCurrentAcceleration();
  Snapshot.ActorRotation = CachedCharacter->GetActorRotation();
  Snapshot.BaseAimRotation = CachedCharacter->GetBaseAimRotation();
  Snapshot.bIsFalling = CachedMovement->IsFalling();
}

void UMyCharacterAnimInstance::NativeThreadSafeUpdateAnimation(float DeltaSeconds) {
  Super::NativeThreadSafeUpdateAnimation(DeltaSeconds);

  // 【工作线程安全】纯值计算，零 UObject 指针访问、零 FindComponentByClass
  const FVector HorizontalVel(Snapshot.WorldVelocity.X, Snapshot.WorldVelocity.Y, 0.0f);
  GroundSpeed = HorizontalVel.Size();
  const bool bHasInputAccel = !Snapshot.CurrentAcceleration.IsNearlyZero(1.0f);
  bShouldMove = (GroundSpeed > 3.0f) && bHasInputAccel;

  if (GroundSpeed > 1.0f) {
    const FVector LocalVel = Snapshot.ActorRotation.UnrotateVector(HorizontalVel);
    LocomotionAngle = FMath::RadiansToDegrees(FMath::Atan2(LocalVel.Y, LocalVel.X));
  } else {
    LocomotionAngle = 0.0f;
  }

  const FRotator AimDelta = UKismetMathLibrary::NormalizedDeltaRotator(
      Snapshot.BaseAimRotation, Snapshot.ActorRotation);
  AimPitch = FMath::ClampAngle(AimDelta.Pitch, -85.0f, 85.0f);
  AimYaw = FMath::ClampAngle(AimDelta.Yaw, -90.0f, 90.0f);
}
```

## 3. GASP 5.8 分层职责（`UChooserTable` + 多 `Pose Search` + `BlendStack`）与 `MotionWarping` 防拉扯守卫

当项目动作库达到近景第三人称写实规模、决定采用 GASP 5.8 路线时，必须先把四层职责拆清，避免 AI 把业务分支塞进单一巨型 `UPoseSearchDatabase` 导致搜出错误姿态且耗时飙升：

1. **轨迹预测输入层（Trajectory Generation）**：在 `NativeThreadSafeUpdateAnimation` 中调用 `UPoseSearchTrajectoryLibrary::PoseSearchGenerateTrajectory`，融合历史采样点与控制器未来意图。注意 **CMC 角色的急停摩擦（`BrakingDecelerationWalking`）和转向速率必须与轨迹预测器的摩擦/转向参数对齐**，否则预测轨迹持续超前于胶囊真实位移，会导致起停阶段反复触发错误的急刹片段。
2. **`UChooserTable` 确定性筛选 + 内嵌多 `UPoseSearchDatabase` 搜索层**：GASP 5.8 不再靠庞大的外部状态机切换数据库，而是由一张外层 `UChooserTable` 先按 `MovementMode`、`StanceTag`（站立／潜行／持枪）、`Gait`（走／跑／冲刺）和地面坡度做**设计师可控的确定性过滤**；表内通过增强的 **`Pose Match Column` 直接关联多个细粒度内部 `UPoseSearchDatabase` 与斜坡 `UBlendSpace`**，只在匹配的最小候选库内做姿态与轨迹代价搜索。
3. **`BlendStack` 惯性化合成层**：`FAnimNode_BlendStack` 承接 `Chooser` 每帧选出的目标片段（Sequence 或 BlendSpace），自动管理多段连续打断时的姿态混合与 Inertialization，须限制最大活跃混合样本数（如 `MaxActiveBlends = 4`）控制骨骼求值成本。
4. **`MotionWarping` 距离与高差防拉扯守卫**：翻越掩体、近战突进吸附必须先过几何门禁再写 Warp Target，并在打断时强制清理：
   - **触发前校验**：计算角色到目标锚点的平面距离 `Dist2D`、高度差 `DeltaZ` 与朝向夹角；超出动作设计区间（例如近战突进只许 `Dist2D ∈ [80 cm, 280 cm]` 且 `|DeltaZ| <= 65 cm`），或沿途 `SweepSingleByChannel(ECC_Pawn)` 被矮墙/深坑阻挡时，立即退回普通原地挥砍或拒绝触发，绝不允许把 `1.2 m` 的跨步硬拉成 `6 m` 太空滑步。
   - **打断必清 Target**：调用 `MotionWarpingComp->AddOrUpdateWarpTargetFromLocationAndRotation(WarpName, TargetLoc, TargetRot)` 播放 Montage 时，必须在 `OnMontageBlendingOut` / `OnMontageEnded` 委托中调用 `MotionWarpingComp->RemoveWarpTarget(WarpName)`，防止受击打断后残留旧坐标把下一次同槽位攻击吸向十米外的旧目标。

## 4. 第二次需求修改（瞄准切换／受击打断不锁死移动）与无头契约测试

**AI 改角色动作最致命的回归 Bug，是在进入攻击或受击时把 `bCanMove = false` 写进开始事件、却指望动作末尾的 `AnimNotify` 解锁——一旦中途被受击打断或切入瞄准，解锁通知被跳过，角色永久原地锁死。** 二改必须以蒙太奇生命周期回调或引用计数 GameplayTag 作为唯一移动锁释放源：

```mermaid
flowchart TD
  Move["基础移动态：CMC 正常响应移动 + Base 步态求值"] -->|"按住 Aim 输入"| Aim["瞄准移动态：bUseControllerRotationYaw=true + UpperBody AimOffset"]
  Aim -->|"松开 Aim 或进入翻滚"| Move
  Move -->|"触发近战 Montage（注册 OnMontageEnded 守卫）"| Atk["攻击承诺态：按动作窗口限速 / 写 WarpTarget"]
  Aim -->|"开火 / 换弹 UpperBody Montage"| Aim
  Atk -->|"受击高优 Montage 抢占 DefaultSlot"| Hit["受击硬直态：旧 Montage 触发 bInterrupted=true 自动清锁与 WarpTarget"]
  Hit -->|"OnMontageBlendingOut 必定回调"| Move
```

| 常见故障与二改回归项 | 根因定位顺序 | 正确修法与验收标准 |
|---|---|---|
| **受击打断攻击后角色永远走不动，或下次挥刀瞬移向旧敌人** | 移动恢复与 `RemoveWarpTarget` 绑在了尾巴帧 `AnimNotify` 上 | 统一绑定 `UAnimInstance::OnMontageEnded`（无论 `bInterrupted` 为 `true` 或 `false` 均执行清理），或由 GAS `UGameplayAbility::EndAbility` 作用域自动移除阻塞 Tag |
| **瞄准中受击或翻滚后，角色朝向锁死在摄像机方向回不到自由转身** | 多处脚本直接裸写 `bOrientRotationToMovement` 与 `bUseControllerRotationYaw` | 抽出单一函数 `RefreshRotationPolicy()`，仅根据当前存活的 `State.Aiming` / `State.RootMotionLock` Tag 派生旋转模式，任何打断退出后重算一次即可自愈 |
| **推墙原地踏步、双倍根运动位移或专用服务器屏外漏命中** | 读了摇杆幅值代替 `Velocity.Size2D()`；混开代码位移与 Root Motion；依赖屏外骨骼帧结算 | 步态只读真实水平速率；`RootMotionFromMontagesOnly` 单一驱动；权威伤害窗在服务端带独立计时兜底，不依赖客户端渲染帧的通知回调 |
| **换枪后左手悬空或手腕翻转 180°** | 武器缺少统一 `ik_hand_l` 挂点，或 IK Effector 空间混用 Component / Bone Space | 武器网格统一建立相对右手的 `ik_hand_l` Socket，在 Control Rig 内固定空间转换并在换弹 Montage 期间平滑降权到 `0` |

交给 Agent 修改 `UAnimInstance`、骨架挂点或战斗 Montage 后，将该 **C++ Automation Test 契约测试**放入编辑器测试模块，通过 `UnrealEditor-Cmd -NullRHI` 在无头模式下秒级拦截“缺 Socket、通知窗口未闭合、未开多线程求值”三类低级破坏：

```cpp
// AnimationContractSpec.cpp —— 无头校验骨骼 Socket、Montage 命中窗口闭合性与 ABP 线程安全契约
#include "Misc/AutomationTest.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Animation/AnimNotifies/AnimNotifyState.h"
#include "Engine/SkeletalMesh.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyGameAnimationContractTest,
    "Project.Animation.RuntimeContract",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyGameAnimationContractTest::RunTest(const FString& Parameters) {
  USkeletalMesh* HeroMesh = LoadObject<USkeletalMesh>(
      nullptr, TEXT("/Game/Characters/Hero/SKM_Hero.SKM_Hero"));
  if (!TestNotNull(TEXT("主角 SkeletalMesh 必须可加载"), HeroMesh)) return false;

  for (const FName RequiredSocket : {FName("hand_r_weapon"), FName("ik_hand_l"), FName("foot_l"), FName("foot_r")}) {
    TestNotNull(*FString::Printf(TEXT("骨骼必须包含挂点 %s"), *RequiredSocket.ToString()),
                HeroMesh->FindSocket(RequiredSocket));
  }

  UBlueprint* AbpAsset = LoadObject<UBlueprint>(
      nullptr, TEXT("/Game/Characters/Hero/ABP_Hero.ABP_Hero"));
  if (TestNotNull(TEXT("ABP_Hero 资产必须存在"), AbpAsset) && AbpAsset->GeneratedClass) {
    const UAnimInstance* AbpCDO = Cast<UAnimInstance>(AbpAsset->GeneratedClass->GetDefaultObject());
    if (TestNotNull(TEXT("ABP CDO 必须继承 UAnimInstance"), AbpCDO)) {
      TestTrue(TEXT("ABP 必须开启 bUseMultiThreadedAnimationUpdate"), AbpCDO->bUseMultiThreadedAnimationUpdate);
    }
    for (const FName PropName : {FName("GroundSpeed"), FName("LocomotionAngle"), FName("bShouldMove"), FName("AimPitch")}) {
      TestNotNull(*FString::Printf(TEXT("ABP 必须保留反射属性 %s"), *PropName.ToString()),
                  AbpAsset->GeneratedClass->FindPropertyByName(PropName));
    }
  }

  UAnimMontage* MeleeMontage = LoadObject<UAnimMontage>(
      nullptr, TEXT("/Game/Characters/Hero/Montages/AM_Hero_MeleeCombo01.AM_Hero_MeleeCombo01"));
  if (TestNotNull(TEXT("近战 Montage 必须可加载"), MeleeMontage)) {
    const float SeqLen = MeleeMontage->GetPlayLength();
    int32 ValidStateWindows = 0;
    for (const FAnimNotifyEvent& Evt : MeleeMontage->Notifies) {
      if (Evt.NotifyStateClass != nullptr) {
        const float Start = Evt.GetTriggerTime();
        const float End = Evt.GetEndTriggerTime();
        TestTrue(TEXT("NotifyState 起始时间不得小于 0"), Start >= 0.0f);
        TestTrue(TEXT("NotifyState 结束时间不得越过片段总长且须大于起始时间"),
                 End > Start + 0.016f && End <= SeqLen + KINDA_SMALL_NUMBER);
        ++ValidStateWindows;
      }
    }
    TestTrue(TEXT("近战 Montage 至少包含 1 个闭合判定/连招 NotifyState 窗口"), ValidStateWindows >= 1);
  }
  return !HasAnyErrors();
}
```

```bash
# 命令行无头执行动画契约回归测试，零 GPU 依赖验证挂点、参数与通知窗口完整性
UnrealEditor-Cmd "<ProjectPath>/<Project>.uproject" \
  -NullRHI -Unattended -NOP4 -NoSplash \
  -ExecCmds="Automation RunTests Project.Animation; Quit" \
  -TestExit="Automation Test Queue Empty" \
  -ReportExportPath="<ProjectPath>/Saved/Automation/Animation"
```

无头测试通过仅证明骨骼挂点、反射参数与蒙太奇时间窗闭合无误；最终的起步重量感、受击打断连按翻滚的恢复顺滑度以及 180° 急转脚底贴地，必须由人在 PIE 与独立打包构建中逐项试玩签收。
