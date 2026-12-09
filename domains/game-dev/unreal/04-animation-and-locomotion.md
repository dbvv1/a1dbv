# 角色动画与运动运行时：从 ABP、Chooser＋Pose Search 到 Mover 边界

**✅ 已有 Unreal 5 项目，默认保留 `UCharacterMovementComponent`（CMC）＋精简 Animation Blueprint（ABP）状态机＋AnimMontage／Layered Blend Per Bone；需要近景高密度起停转身且已有成套动捕库时，再在 UE 5.8 评估 `Chooser + Pose Search`（GASP 5.8 架构）。** 角色胶囊的位置与网络预测继续由移动组件裁决，动画蓝图只消费线程安全快照与蒙太奇事件，不让多个系统同时争抢 Actor Transform。资产生产、重定向与骨架规范沿[动画制作链](../assets/animation.md)，Unity 对照见 [Unity 动画运行时](../unity/04-animation-runtime.md)，技能结算所有权沿[战斗模块](../05-gameplay-architecture.md#7-战斗与技能先统一结算再决定-gas)。

本页基于 Epic 官方 UE 5.8 文档、GASP 5.8 更新说明与公开论坛答复整理工程接入契约；未在无显卡容器内启动 Unreal Editor，根运动手感、IK 接触与目标设备帧耗须在本地工程 PIE 与打包版实测。

## 1. 先按镜头与动作库规模选底座，不为追新拆掉稳定 CMC

**单人或小团队的第一优先级是“操控响应清楚、出手与受击可读”，而不是把第三人称写实样例整包搬进项目。** UE 5.8 在角色动画线上的核心变化是：[Game Animation Sample Project（GASP）5.8 更新](https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8)将 **Chooser 表与内部多个 Pose Search Database、Blend Space、Blend Stack 深度合一**，并将 **Control Rig Physics** 推进至 Beta；与此同时，新一代移动框架 **Mover** 仍处于 API 演进期。

| 当前需求与项目阶段 | 推荐底座与接入起点 | 适用边界与何时不用 |
|---|---|---|
| 常规独立动作／射击／俯视角，动作集可控（10–40 条核心片段） | ✅ **`CMC` + ABP 状态机 + Blend Space + Montage**（上身瞄准／换弹用 `Layered Blend Per Bone` + `AimOffset`） | 状态跳线随武器／姿态指数膨胀前都够用；逻辑直观、网络同步成熟 |
| 近景第三人称角色，已有充沛起停、急转、斜坡动捕库 | 🧪 **UE 5.8 `Chooser`（内嵌 `Pose Match Column`／多 `Pose Search Database`）+ `Blend Stack`** | 搜索不会凭空造出缺失的后退或负重步态；小动作集硬上 Motion Matching 只会增加数据库标注负担 |
| 跨越掩体、处决、近战吸附需要把固定动作对齐世界目标 | ✅ **`Motion Warping` 插件**（在 Montage 窗口内动态缩放／旋转根位移对齐 Warp Target） | 目标超出合理距离／高差时应切换动作或拒绝触发，不能靠无限拉伸步幅硬贴 |
| 受击局部物理晃动、装备挂件惯性或倒地过渡 | 🧪 **UE 5.8 `Control Rig Physics`（Beta）** 或局部 `RigidBody` AnimNode | 仅用于局部次级物理表现，主胶囊碰撞与玩法位置仍归移动组件 |
| 新建早期原型，想摆脱 CMC 刚性人类假设（如非人形／多重力载具） | 👀 **`Mover`（Experimental / Beta 演进中）** | Epic 官方明确 Mover 仍有 API 变动、仅建议早期新项目评估；**已有稳定 CMC＋联网预测的项目切勿把动画升级与换 Mover 捆绑推进** |

**样本许可红线（先核再碰）：** GASP 在 Fab 上的商品页明确标注 **`Allows usage with AI: No`**，且资产许可仅限在 Unreal Engine 项目内使用。可以用官方文档与公开架构理解 `Chooser + Pose Search` 的接线关系，**不要把 GASP 资产拆给外部生成模型训练或跨引擎搬运**。

**依据**：[GASP UE 5.8 官方技术博客（2026-08-12）](https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8)、[UE 5.8 发布说明](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available)、[Motion Matching 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/motion-matching-in-unreal-engine)、[Motion Warping 文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/motion-warping-in-unreal-engine)、[Epic 关于 Mover 路线图的官方答复（2026-08-25）](https://forums.unrealengine.com/t/any-roadmap-updates-on-mover/2833898)；核实截至 2026-12-08。

## 2. 首版线程安全接线：主线程算快照，工作线程求姿态

**不要在 AnimGraph 或 `BlueprintUpdateAnimation` 里每帧跨对象链式 `Cast` 查玩法组件。** UE5 动画性能与可维护性的第一准则是把“游戏线程读取移动／玩法状态”与“工作线程纯数据求值”彻底分开（启用 `Property Access` 或 `BlueprintThreadSafeUpdateAnimation`），保证同屏多单位时动画求值能跑在多线程 Worker 上。

```mermaid
flowchart LR
  Input["Enhanced Input / AI 状态"] --> CMC["CMC 速度 / 加速度 / 接地 / 转向求解"]
  Input --> Combat["玩法资格 / GameplayTag / Montage 触发"]
  CMC --> Snap["游戏线程快照结构体（局部速度 / 坡度 / 瞄准角 / 姿态 Tag）"]
  Combat --> Snap
  Snap -->|"Thread-Safe Property Access"| Eval["工作线程求值：状态机 或 Chooser + Pose Search"]
  Eval --> Layer["分层合成：UpperBody Montage + AimOffset"]
  Layer --> Rig["接触修正：Control Rig Foot IK / Hand IK / Physics"]
  Rig --> Out["最终骨骼姿态（仅驱动音频 / Niagara 表现通知）"]
```

**守住三条职责接缝，Agent 改蓝图或 C++ 时才不会改出双倍位移或丢伤害：**

1. **CMC → 动画快照（只读单向流）**：在 C++ 基类 `UAnimInstance::NativeUpdateAnimation` 中一次性提取水平速率 `GroundSpeed`、局部移动方向角、是否有输入加速度（区分“主动奔跑”与“惯性滑行停步”）、`bIsFalling` 以及当前武器／姿态 `FGameplayTag`，工作线程的 `NativeThreadSafeUpdateAnimation` 只做纯数学插值与拐点判定。
2. **玩法 → 动作（Montage 与 Motion Warping）**：攻击、翻滚、交互由权威玩法逻辑或 GAS `GameplayAbility` 触发 Montage；需要对齐掩体或处决点时，在触发前向 `UMotionWarpingComponent::AddOrUpdateWarpTargetFromLocationAndRotation` 写入命名目标点，若中途打断则同步清理 Warp Target。
3. **AnimNotify → 纯表现 vs 权威窗口**：脚步声、刀光 Niagara 用普通非阻塞通知即可；攻击判定窗、无敌帧、连招取消窗若借助 `UAnimNotifyState` 标记，必须在服务端／权威逻辑层拥有独立兜底计时，防止客户端低帧率或专用服务器骨骼更新降频（`VisibilityBasedAnimTickOption`）漏触发结算！

## 3. 常见失真排障与无头契约校验

| 常见故障现象 | 根因定位顺序 | 正确修法（避免 AI 乱打补丁） |
|---|---|---|
| **推墙原地踏步或起停严重滑步** | 先核输入向量 vs 胶囊实际速度，再核走跑 Blend Space 支撑脚相位 | 步态速率必须读 `Velocity.Size2D()` 而非摇杆输入幅值；走与跑循环须统一左脚或右脚触地为 `0.0` 相位起点 |
| **开启根运动后角色瞬移双倍距离或联机疯狂拉回** | 同时启用了 Montage Root Motion 与外部代码 `Launch`／手动 `SetActorLocation` | 明确单一路径：常规走跑用 CMC 速度驱动（Root Motion Mode 设 `RootMotionFromMontagesOnly`），仅翻滚／重击 Montage 期间交由 CMC 消费根运动并走网络预测 |
| **专用服务器或屏外敌人不结算近战命中** | `USkeletalMeshComponent` 默认屏外不更新骨骼，导致依赖骨骼插槽或 AnimNotify 的逻辑停摆 | 权威玩法命中不依赖视觉骨骼帧；确需服务端采样骨骼盒体时将对应角色设为 `AlwaysTickPoseAndRefreshBones` 并核算 CPU 预算 |
| **换枪后左手悬空或手腕翻转 180°** | 武器缺少统一 `LeftHandIK` Socket，或 IK Effector 空间混用了 Component Space 与 Bone Space | 在武器静态／骨骼网格统一建立相对右手的 `ik_hand_l` 挂点，在 Control Rig 内固定空间转换并在换弹 Montage 阶段平滑降权到 `0` |

**交给 Agent 修改 C++ `AnimInstance` 或动作配置表后，先在命令行跑自动化契约检查再进 PIE 看画面：**

```bash
# 运行项目注册的动画参数 / Socket / Montage 资产完整性 Automation Spec（无头快速回归）
UnrealEditor-Cmd "<ProjectPath>/<Project>.uproject" \
  -NullRHI -Unattended -NOP4 -NoSplash \
  -ExecCmds="Automation RunTests Project.Animation; Quit" \
  -TestExit="Automation Test Queue Empty" \
  -ReportExportPath="<ProjectPath>/Saved/Automation/Animation"
```

无头测试只能证明“所有武器都带必需握持 Socket、Montage 引用未断、状态参数无空指针”；最终的起步重量感、180° 急转脚底贴地与持枪近景视差，必须由人在 PIE 与独立打包构建中按固定测试场逐项验收。
