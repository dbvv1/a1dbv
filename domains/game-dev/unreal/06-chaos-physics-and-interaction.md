# Chaos 物理交互与机关：Physics Handle、碰撞通道与异步步边界

**✅ 普通屏幕的 3D 拾取、搬运、投掷与推门／拉抽屉机关，在 Unreal 5.8 默认采用原生 `UPhysicsHandleComponent` ＋ `UPhysicsConstraintComponent` ＋ 独立交互碰撞通道（Trace／Object Channel），确保每帧只有一个驱动源向 Chaos 刚体写目标。** 仅做背包检视或纯视觉持握时切换显式运动学挂载，不为一只木箱引入整套布娃娃或复杂网络物理同步。Unity 对照见 [Unity 物理交互](../unity/06-physics-interaction.md)，角色胶囊移动碰撞沿[角色运动模块](../04-client-modules.md#3d-角色运动先选想要的控制再选碰撞求解方式)。

本页整理自 Epic 官方 Chaos 物理组件、碰撞过滤与异步物理步（Async Physics Tick）文档；未在容器内运行 PIE 物理模拟，弹簧刚度、阻尼与高速防穿模（CCD）阈值须结合具体道具质量在工程内实测标定。

## 1. 方案选型：按玩家能感知的接触承诺定组件

| 玩法交互场景 | UE 5.8 推荐做法 | 常见误用与防坑边界 |
|---|---|---|
| 拾取轻／重箱子，搬运时会被门框和墙壁自然挡住，可压下重力踏板 | ✅ **`UPhysicsHandleComponent`**（抓取命中骨骼／刚体，每帧更新 `SetTargetLocationAndRotation`） | 严禁用 `AttachToComponent` 强绑摄像机再每帧 `SetActorLocation(bSweep=false)`，否则箱子直接穿墙且丢失质量阻力感 |
| 铰链门（带限位角度与回弹阻力）、单轴滑轨抽屉、拉杆机关 | ✅ **`UPhysicsConstraintComponent`**（锁死其余自由度，仅开放单一 Angular Swing／Twist 或 Linear 轴并配 Motor／软限位） | 门扇不要靠 Tick 手写插值硬转碰撞盒，否则会把贴门站立的角色挤进墙体内部 |
| 阅读信件、端详钥匙、纯武器切枪展示（不要求推撞世界） | ✅ 显式退出物理模拟，挂载到检视锚点并暂关世界碰撞；放回时做一次 `SweepSingleByChannel` 找合法落点 | 不能在墙体内直接恢复 `SetSimulatePhysics(true)`，否则 Chaos 解穿透会把物体高速弹飞 |
| 高速投掷物或重物砸碎易碎掩体 | 🧪 投掷期对小体积高速刚体按需开 **`bUseCCD = true`**；破碎表现按预算选预切片静态替换或 **Chaos Geometry Collection** | 全场碎块常驻模拟会拖垮低配 CPU；碎块落地静止后及时休眠或降为无碰撞装饰层 |
| 开启了 **Async Physics Tick** 的工程自定义力场／载具物理 | 👀 必须在 **`FAsyncPhysicsTickCallback`（物理线程）** 读写 `Chaos::FRigidBodyHandle_Internal`，严禁在普通 `Actor::Tick` 混写刚体状态 | 游戏线程与异步物理步帧率解耦后，跨线程直接调同步 Transform API 会造成抖动或竞态异常 |

**依据**：[UE Physics Components 官方文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-components-in-unreal-engine)、[Collision Filtering 说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine)、[Async Physics Tick 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/async-physics-tick-in-unreal-engine)；核实截至 2026-12-08。

## 2. 首版单一写者管线与两个必防的经典物理 Bug

**90% 的 AI 生成物理拾取代码都会踩中两个经典漏洞：① 隔着玻璃或薄墙把房间里的箱子吸出来；② 玩家低头抓起脚下木箱直接把自己“踩着箱子飞上天”。** 首版接线必须把视线遮挡过滤与角色脚底忽略写进同一条状态合同：

```mermaid
flowchart LR
  Trace["1. 相机单通道射线（同时检 Visibility 遮挡 + Interactable 目标）"] --> Filter["2. 校验距离、质量上限且非玩家当前站立支撑物（GetMovementBase）"]
  Filter --> Grab["3. GrabComponentAtLocationWithRotation + 设为对 Pawn 忽略踩踏抬升"]
  Grab --> Drive["4. 单一更新源：根据相机锚点更新 TargetLocation（超距自动脱手）"]
  Drive --> Release["5. ReleaseComponent：还原碰撞响应 / 阻尼，按需施加一次投掷冲量"]
```

**四个在接入当天就要锁死的碰撞与解耦细节：**

1. **防穿墙拾取**：射线查询不能只勾自定义的 `Interactable` Object Channel；必须让墙体、门板对该 Trace Channel 返回 `Block`，只有首段未被墙体阻挡且命中实现了交互接口的 `UPrimitiveComponent` 才允许抓取。
2. **防“踩箱升天”（Prop Surfing Bug）**：抓取瞬间先检查 `Character->GetMovementBase() != TargetComp`，并在持有期间调用 `Character->MoveIgnoreActors.Add(TargetActor)` 或将手持物切到不作为角色站立基底的碰撞 Preset（仍保留与世界墙地的 `Block`），释放且确认不与玩家胶囊重叠后再还原。
3. **被卡住超距自动脱手**：当重箱被门框卡住而玩家继续后退转身时，对比 `TargetLocation` 与刚体实际质心距离；超过阈值（例如 `1.2 m`）或绳索视线被实墙彻底切断超过 `0.25 s`，主动触发 `ReleaseComponent()`，避免弹簧累积巨大拉力把箱子高速弹射穿模。
4. **物理与机关逻辑解耦**：重力踏板读取接触集合内的有效质量总和并经过 `0.15 s` 防抖后再向门发送玩法解锁信号，避免箱子落地微弹一下就导致机关反复开关鬼畜。

```cpp
// 核心抓取与超距保护契约示例（仅保留单一写者边界，省略头文件样板）
void UPropGrabComponent::TryGrab(UPrimitiveComponent* HitComp, const FVector& HitLocation) {
  if (!HitComp || !HitComp->IsSimulatingPhysics()) return;
  ACharacter* OwnerChar = Cast<ACharacter>(GetOwner());
  if (OwnerChar && OwnerChar->GetMovementBase() == HitComp) return; // 禁止直接抓起脚下站立支撑物

  HitComp->WakeAllRigidBodies();
  PhysicsHandle->GrabComponentAtLocationWithRotation(
      HitComp, NAME_None, HitLocation, HitComp->GetComponentRotation());
  HeldComponent = HitComp;
}

void UPropGrabComponent::TickHandle(const FVector& GoalLocation, const FRotator& GoalRotation) {
  if (!HeldComponent.IsValid()) return;
  const float Separation = FVector::Dist(GoalLocation, HeldComponent->GetComponentLocation());
  if (Separation > MaxHoldSeparationCm) {
    ReleaseHeld(FVector::ZeroVector); // 卡门超距优雅脱手，绝不积攒巨额弹射力
    return;
  }
  PhysicsHandle->SetTargetLocationAndRotation(GoalLocation, GoalRotation);
}
```

## 3. 交给 AI 的二改任务与验收清单

- **首版测试房**：在同一关卡摆齐 `5 kg` 轻木箱、`60 kg` 重铁箱（降插值速率或限推不可举）、`0°–95°` 限位铰链门、单轴抽屉与需要 `40 kg+` 持续压住才开门的踏板。
- **二改压力测试**：增加“易碎瓷瓶（碰撞冲量超阈值破碎并触发声音警报）”与“存读档恢复（读档后踏板上的重箱仍在原位保持门开启，不会因初帧掉落冲击误触发破碎）”。

| 验收项 | 检查方法 | 常见 AI 假完成模式 |
|---|---|---|
| 隔墙／隔门不可抓取 | 站在薄墙与关闭的玻璃窗外对准室内道具按交互键 | 只按 `SphereOverlapActors` 搜半径内道具，忽略了墙体视线遮挡 |
| 贴墙旋转与顶角释放不穿模 | 把长条木箱怼进墙角快速甩鼠标转身并松手 | 用 `SetActorLocation` 兜底“跟不上就瞬移过来”，直接把箱子塞进墙外虚空 |
| 脚下自举与贴门挤压安全 | 跳上箱子低头狂按拾取；站在铰链门挥动路径上开关门 | 未屏蔽 `MovementBase` 导致角色连人带箱起飞，或门扇把玩家挤穿地板 |
| 读档幂等与静止休眠 | 箱子压住踏板存盘→重开加载→观察门态与 `stat Chaos` 活跃刚体数 | 读档首帧箱子高处砸落重复播开门音效／震碎易碎品，或全场道具永不休眠 |
