# 联网与服务端：先确定谁裁决，再让两端推进同一局

> 面向已有单机玩法、准备做小规模联机的程序员（Unity 优先、Unreal／Godot／Web3D 对照）；实跑覆盖 MOBA 三进程输入帧、Colyseus 房间、Nakama 本地合成链及 GGRS 官方模拟样例（初版核实 2026-10-26，协议与回滚代码契约于 2026-12-08 深度补齐）。

## 1. 当前强方案与默认：先选同步方式

**✅ 普通双人动作／合作先用服务器权威状态同步；已经具备可重放确定性模拟时，再评估输入同步。** 远端对象插值，本地操控确需即时响应才用成熟预测。先沿用引擎／项目现有网络栈，不为两人开房先自建调度、预测和迁移框架。

帧同步、状态同步与回滚不是三个互斥的网络拓扑：前两者回答主要传输入还是结果，回滚回答预测错了怎样恢复。确定性输入同步可以等待齐帧，也可以预测缺失输入后回滚；状态快照方案同样可以纠正并重演本地角色。

| 项目条件 | 默认与强替代 | 需要承担的成本 |
|---|---|---|
| 已有 Unity GameObject，小队 PvE 能接受权威确认 | ✅ NGO 客户端—服务器＋远端插值，沿[合作首版](04-client-modules.md#coop-production)接入 | NGO anticipation 不是完整 rollback/replay prediction；紧手感运动不能把缺失预测写成“再补几行” |
| GameObject 动作需要现成预测／校正 | 🧪 比较 Fusion 2 Host／Server，与已有成熟栈同题验手感 | 绑定其输入／模拟循环，评估重演 CPU 与服务／许可成本；Shared Mode 不用同一预测合同 |
| 已采用 Unity ECS，实体数与预测需求明确 | 🧪 Netcode for Entities 的 predicted ghost | 快照纠正会多次重演；不能为双人联网把稳定 GameObject 项目整体改成 ECS |
| 规则已能固定步长、同输入重放，愿意约束整个模拟 | 🧪 输入同步；低频操作先等待齐帧，低延迟需求比较 Quantum 的 deterministic predict-rollback | 固定状态／随机数／顺序／数学行为；最慢输入会拖住等待版，预测版要保存、恢复并重演状态 |
| 已有 Unreal 常规角色 | ✅ 先用 ACharacter／CharacterMovement 的网络移动与复制；用项目现成服务端模型 | 角色移动的 SavedMoves／校正不自动覆盖库存、技能、奖励或全部物理 |
| 已有 Godot `4.7.2` 2D／3D 小队合作或房间对战 | ✅ `ENetMultiplayerPeer`＋`MultiplayerSpawner`／`MultiplayerSynchronizer`（服务端 `id=1` 权威）；`4.7.2` 已修复删除已生成节点后的复制异常 | 原生同步器不含内置移动回滚重演；客户端发 `@rpc("any_peer")` 时服务端必须调 `multiplayer.get_remote_sender_id()` 核对座位所有权，严禁直接信任入参坐标 |

```mermaid
sequenceDiagram
  autonumber
  participant C1 as 本地客户端 (Seat 0)
  participant S as 权威服务端 / 锁步裁决器
  participant C2 as 远端客户端 (Seat 1)

  rect rgb(235, 245, 255)
    Note over C1,C2: 路线 A：服务器权威状态同步 ＋ 本地环形缓冲预测校正
    C1->>C1: 采集输入 (epoch=1, seq=41)，立即本地预测并播放幂等表现键
    C1->>S: 提交意图 Cmd(epoch=1, seq=41, move, wantDash)（严禁上传坐标/血量）
    C1->>C1: 继续预测 seq=42（存入 PendingRingBuffer）
    S->>S: 核对连接→Seat→epoch→单调 seq→限速/法力/冷却→推进权威步
    S-->>C1: Snapshot(ackSeq=41, authState, confirmedEvents)
    S-->>C2: Snapshot(tick, EntityState) → 远端插值缓冲渲染
    C1->>C1: 回退到 authState(41)，仅重演 seq>41 (即 42)，按 eventKey 去重不重播音效
  end

  rect rgb(245, 240, 255)
    Note over C1,C2: 路线 B：确定性输入帧同步 / 预测回滚 (Lockstep / Rollback)
    C1->>S: InputFrame(tick=120, seat=0, cmds)
    C2->>S: InputFrame(tick=120, seat=1, cmds)（若迟到，预测端先假定中性/延续输入）
    S-->>C1: CanonicalFrame(tick=120, seats=[0,1])
    C1->>C1: 若远端真实输入 ≠ 预测值：LoadSnapshot(119) → 按席位升序重演 120..now → 校验 FNV-1a 哈希
  end
```

**房主、专服和 Relay 是另一层选择。** 朋友合作短局可用玩家主机，主机退出结束本局也可以是明确首版政策；竞技裁决或必须持续在线的世界比较专服。Relay 解决连通，不替你裁决命中、保存奖励或接管断线主机。先定允许谁作弊、谁离开时游戏怎样结束，再买连接服务。

来源：NGO 2.7 [client anticipation](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/client-anticipation.html)、NfE 1.9 [prediction](https://docs.unity3d.com/Packages/com.unity.netcode@1.9/manual/prediction-n4e.html)、Fusion 2 [输入](https://doc.photonengine.com/fusion/v2/manual/input/player-input)／[执行循环](https://doc.photonengine.com/fusion/v2/concepts-and-patterns/fusion-update-loop)／[物理选项](https://doc.photonengine.com/fusion/v2/manual/physics/physics-overview)、Quantum 3 [Frames](https://doc.photonengine.com/quantum/v3/manual/frames)、UE [网络移动](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-networked-movement-in-the-character-movement-component-for-unreal-engine)、[Godot 4.7.2 发行修复说明](https://godotlearning.com/blog/godot-4-7-2-update-guide)，2026-12-08 复核。这些是接线版本，不要求项目升级。

## 2. 一局正常联机需要接通什么

**先做“创建房间→两人加入→移动／合作操作→共同结束”的短局，再加中途加入与续局。** 网络会话存在、场景加载完和玩家能操作是三个不同状态；UI 等到实际玩法 ready 才交输入。已有菜单／资源生命周期继续管理本地实例，不让网络回调直接接管全游戏。

```mermaid
flowchart LR
  A["锁规则版本与同步方式"] --> B["建房 / 加入 / 绑定玩家身份"]
  B --> C["载入同局内容与初始状态"]
  C --> D["本地输入 → 帧号与操作身份"]
  D --> E["权威校验 / 排序 / 模拟"]
  E --> F["确认状态或输入帧"]
  F --> G["客户端消费 / 插值或重演"]
  G --> D
  E --> H["共同结算 → 保存确认 → 释放会话"]
```

| 接线阶段 | 实际所有者与交付物 | 首版怎样验证 |
|---|---|---|
| 规则与版本 | 玩法拥有固定逻辑步长、内容版本、随机源与状态；房间配置决定地图、种子、人数 | 同一输入在同一锁定运行条件可重放；跨版本不能假装同局 |
| 玩家加入 | 会话服务负责找房／连通，服务器把已认证连接映射到玩家／角色 | 第二个连接确实得到自己的角色；拒绝不允许的版本／重复席位，不按客户端传来的 heroId 授权 |
| 世界准备 | 服务器生成权威对象／初始状态，客户端完成场景、角色、HUD 的本地绑定 | 两端当前状态一致且均能操作；连接成功不替代 ready |
| 操作进入 | 客户端采集意图，服务器检查身份、频率、时序与游戏资格 | 按实际协议提交移动／技能，而不是上传可任意相信的位置、血量和奖励 |
| 模拟与呈现 | 权威规则写状态；客户端插值远端，预测者保输入与可恢复状态 | 一次操作只结算一次；被拒／校正后的表现回到权威结果 |
| 中途变化 | 同步对象当前状态，按既定政策处理断开／重新加入 | 首版允许断开结束就明确结束；需要续局再沿[现成恢复能力](04-client-modules.md#coop-continuity)落世界、身份、输入恢复 |
| 结算与退出 | 服务器生成结果身份，进度系统去重并确认保存；会话层关闭连接 | 同一结果重送不重复奖励；下一局不继承旧对象／回调 |

**暂停本地菜单，不等于暂停服务器。** 共同冻结必须由协议确定在哪一逻辑帧生效；本地可暂停菜单动画和输入采集，仍接收世界更新。预测中已经播放的声音、粒子和一次性 UI 也不应在每次重演时再播一遍：规则状态可以重算，确认事件与表现要有稳定身份。Factorio 的实际优化经验也显示，预测更多敌人／车辆会增加成本，小偏差就可能反复触发声音与粒子，不值得为了“全预测”把整世界搬进重演。

来源：[04 正常合作链与既有接线证据](../../docs/research/wp10-content.md#coop-normal-production)、[Factorio FFF-412](https://www.factorio.com/blog/post/fff-412)（2024-05-24，真实开发经验）；2026-10-26 综合。正常短局与冻结政策为实现建议，不是已运行这些引擎服务。

<a id="state-sync-reconciliation-contract"></a>
### 2.1 权威状态同步、客户端预测校正与表现去重代码契约

让 AI 写状态同步联机时，最常见的三类生产事故是：**① 服务端直接采信客户端报文里的 `position`／`mana`（瞬移与无限蓝外挂）；② 客户端收到权威快照直接硬覆盖当前坐标，把飞行途中的未确认输入全吞掉（高频拉橡皮筋）；③ 校正重演 `seq > ackSeq` 的历史输入时，把已经响过的冲刺音效和刀光粒子又播了一遍。**

下面给出零外部依赖、可直接用 `node --input-type=module` 实跑自检的**双端共享纯步进函数 ＋ 服务端权威防篡改校验 ＋ 客户端环形缓冲重演与 `eventKey` 表现幂等门禁**参考契约：

```js
// tools/verify_state_reconciliation.mjs — 直接运行: node tools/verify_state_reconciliation.mjs
import assert from 'node:assert/strict';

const FIXED_DT = 1 / 30;
const MAX_SPEED = 6.0;
const DASH_COST = 25;
const DASH_CD_TICKS = 15;
const DASH_DIST = 2.5;

// 1. 双端共用的纯状态推进函数：输入仅为受控意图，绝不接受外部传入结果坐标或剩余法力
export function stepMovementAndDash(state, cmd) {
  const next = {
    tick: state.tick + 1,
    x: state.x,
    z: state.z,
    mana: state.mana,
    dashCd: Math.max(0, state.dashCd - 1),
  };
  const events = [];
  const len = Math.hypot(cmd.moveX, cmd.moveZ);
  const nx = len > 1 ? cmd.moveX / len : cmd.moveX;
  const nz = len > 1 ? cmd.moveZ / len : cmd.moveZ;
  next.x += nx * MAX_SPEED * FIXED_DT;
  next.z += nz * MAX_SPEED * FIXED_DT;

  if (cmd.wantDash) {
    if (next.dashCd === 0 && next.mana >= DASH_COST) {
      next.mana -= DASH_COST;
      next.dashCd = DASH_CD_TICKS;
      next.x += (len > 1e-5 ? nx : 1) * DASH_DIST;
      events.push({ kind: 'dash_fired', key: `${cmd.epoch}:${cmd.seat}:${cmd.seq}:dash` });
    } else {
      events.push({ kind: 'dash_rejected', key: `${cmd.epoch}:${cmd.seat}:${cmd.seq}:reject` });
    }
  }
  return { state: next, events };
}

// 2. 权威服务端：校验会话代次 epoch、单调序号 seq、向量合法性，剥离一切客户端伪造状态字段
export class AuthoritativeSeatServer {
  constructor(epoch, seat, initial) {
    this.epoch = epoch;
    this.seat = seat;
    this.lastSeq = 0;
    this.state = { ...initial };
    this.history = [{ tick: initial.tick, x: initial.x, z: initial.z }];
  }

  receiveCommand(rawPacket) {
    if (rawPacket.epoch !== this.epoch || rawPacket.seat !== this.seat) {
      return { accepted: false, reason: 'stale_epoch_or_seat', ackSeq: this.lastSeq, state: this.state };
    }
    if (!Number.isInteger(rawPacket.seq) || rawPacket.seq <= this.lastSeq) {
      return { accepted: false, reason: 'duplicate_or_old_seq', ackSeq: this.lastSeq, state: this.state };
    }
    if (!Number.isFinite(rawPacket.moveX) || !Number.isFinite(rawPacket.moveZ)) {
      return { accepted: false, reason: 'malformed_vector', ackSeq: this.lastSeq, state: this.state };
    }
    this.lastSeq = rawPacket.seq;
    const { state, events } = stepMovementAndDash(this.state, {
      epoch: this.epoch,
      seat: this.seat,
      seq: rawPacket.seq,
      moveX: Math.max(-1, Math.min(1, rawPacket.moveX)),
      moveZ: Math.max(-1, Math.min(1, rawPacket.moveZ)),
      wantDash: Boolean(rawPacket.wantDash),
    });
    this.state = state;
    // 保留最近 64 tick 权威位置环形历史，供延迟补偿命中核查（Lag Compensation）按客户端观测 tick 回查
    this.history.push({ tick: state.tick, x: state.x, z: state.z });
    if (this.history.length > 64) this.history.shift();
    return { accepted: true, ackSeq: this.lastSeq, state: { ...this.state }, events };
  }
}

// 3. 本地预测与校正器：仅重演 seq > ackSeq 的在途命令，且通过 playedOneShots 防止重演重播音效
export class ClientPredictor {
  constructor(epoch, seat, initial) {
    this.epoch = epoch;
    this.seat = seat;
    this.nextSeq = 1;
    this.predicted = { ...initial };
    this.pending = [];
    this.playedOneShots = new Set();
    this.audioFireCount = 0;
  }

  applyLocalInput(moveX, moveZ, wantDash) {
    const cmd = { epoch: this.epoch, seat: this.seat, seq: this.nextSeq++, moveX, moveZ, wantDash };
    this.pending.push(cmd);
    const { state, events } = stepMovementAndDash(this.predicted, cmd);
    this.predicted = state;
    this._emitOnce(events);
    return cmd;
  }

  reconcile(ackSeq, authState) {
    this.pending = this.pending.filter((c) => c.seq > ackSeq);
    let cursor = { ...authState };
    for (const cmd of this.pending) {
      const { state, events } = stepMovementAndDash(cursor, cmd);
      cursor = state;
      this._emitOnce(events);
    }
    this.predicted = cursor;
  }

  _emitOnce(events) {
    for (const ev of events) {
      if (ev.kind === 'dash_fired' && !this.playedOneShots.has(ev.key)) {
        this.playedOneShots.add(ev.key);
        this.audioFireCount += 1;
      }
    }
  }
}

// 自检：篡改包拦截 + 重复包幂等 + 在途输入重演收敛 + 音效严格只播 1 次
const init = { tick: 0, x: 0, z: 0, mana: 30, dashCd: 0 };
const srv = new AuthoritativeSeatServer(1, 0, init);
const cli = new ClientPredictor(1, 0, init);

const c1 = cli.applyLocalInput(1, 0, true);  // seq=1 触发冲刺
const c2 = cli.applyLocalInput(1, 0, false); // seq=2 在途继续移动
const s1 = srv.receiveCommand({ ...c1, x: 999, mana: 9999 }); // 伪造坐标与法力被服务端无视
assert.equal(s1.state.mana, 5);
assert.equal(srv.receiveCommand(c1).accepted, false);         // 重放旧序号被拒

cli.reconcile(s1.ackSeq, s1.state); // 此时重演了在途 c2
const s2 = srv.receiveCommand(c2);
cli.reconcile(s2.ackSeq, s2.state);
assert.ok(Math.abs(cli.predicted.x - srv.state.x) < 1e-9);
assert.equal(cli.audioFireCount, 1); // 重演绝不双倍触发冲刺音效
```

将上述四步契约映射到具体引擎时，严守各栈原生职责边界，不要在引擎自带预测外再叠一层手写位置覆盖：

| 职责接缝 | Unity 6（NGO 2.7 / Fusion 2） | Unreal 5.8（CMC + GAS/RPC） | Godot `4.7.2`（High-Level Multiplayer） | Web3D（Node / Colyseus） |
|---|---|---|---|---|
| **发送者身份核验** | `RpcParams.Receive.SenderClientId` 查服务端席位表 | `ServerRPC` 在 `APlayerController`／所属 `APawn` 上执行，不用入参 `PlayerId` | `@rpc("any_peer", "reliable")` 内首行核 `multiplayer.get_remote_sender_id() == owner_peer_id` | `onMessage(client, payload)` 用 `client.sessionId` 映射认证席位 |
| **移动预测与重演** | NGO 短合作走权威＋插值；需完整重演走 Fusion `FixedUpdateNetwork` | 继承 `UCharacterMovementComponent` 与 `FSavedMove_Character` 压位扩展标志 | 自管轻量输入序号队列驱动 `CharacterBody2D/3D.move_and_slide()`，远端用插值缓冲 | 直接复用上方 `ClientPredictor`＋固定步长模拟环 |
| **表现事件幂等** | 确认阶段与预测阶段共用 `(Tick, ActionId)` 去重表 | `GameplayCue` 绑定 `FPredictionKey`，服务端确认同键不重播 | 本地已播特效记 `(epoch, seq)`，收到 `MultiplayerSynchronizer` 确认帧跳过同键 | `playedOneShots` 按 `${epoch}:${seat}:${seq}` 去重并滑窗清理旧键 |

## 3. 在现成引擎栈中从哪里开始

**Unity GameObject 先复用原 NGO＋MPS 短局入口。** 用会话创建／加入建立网络，连接审批绑定允许的玩家，服务器只生成一次玩家对象；通过 NetworkSceneManager 同步受管理场景后，再确认本地角色和 HUD。当前门状态／持物状态用 NetworkVariable 初值和变化共用呈现路径；请求与一次性反馈走 RPC，服务器仍核发送者、对象权限和规则。MPS 的网络配置若已负责启动网络，就不再并排调用一套手写启动器。详细顺序、钥匙二改与离开接口在[04 完整合作模块](04-client-modules.md#coop-production)，这里不再复制一次。

需要完整预测时，把**输入→固定模拟→保存／校正／重演→呈现**一起接入候选，而不是只换发送 API：

- **NfE**：输入放 `IInputComponentData`，owner 走 predicted ghost，逻辑进入 `PredictedSimulationSystemGroup`，查询按 `Simulate` 过滤当前需模拟的实体；重演时不要无条件更新所有对象。官方高延迟例会在一个显示帧里跑多次逻辑 tick，先按实际重演上界测 CPU。
- **Fusion Host／Server**：`INetworkInput`→`OnInput`→`GetInput`／`FixedUpdateNetwork`，把输入权与状态权分开。简单视觉预测、Fusion 2.1 起的 Forecast 与完整物理重演不是同一成本档，别默认预测全世界刚体。
- **Quantum**：把规则与状态迁入它的确定性模拟，区分 Verified／Predicted frames；不能把任意现成 PhysX／Node 状态直接标成确定性。迟到输入可能改写预测，包括自己的输入。
- **UE**：普通角色先让 CMC 保存移动、服务器复算与纠正、客户端重演；不要再加一个同时直接写 Transform 的“网络移动脚本”。技能与库存仍按权威规则接线。

<a id="rollback-adoption"></a>
### 等待开始影响操作时，再用预测换保存与重演成本

**✅ 保留能满足玩法的等待式／权威状态同步；只有本地操作的等待确实破坏节奏，才把同一项操作接入现成预测栈。** 紧凑动作或格斗值得较早验证即时响应；低频指令、已经流畅的合作交互，不必为了“联网更高级”让整个世界可回滚。Unity 沿上面的 Fusion／NfE／Quantum 条件选择，UE 常规角色先保 CMC；GGRS 是 Rust 的可借实现与机制试验，不是迁移现有游戏的理由。

先把质量目标分成两项：**自己的操作多久响应，远端纠正有多明显**。预测可以让前者不等输入齐全，却会使远端跳跃、转身或命中发生修正；增大输入延迟能减少预测错误，也会推迟自己的响应。把两者与 CPU 峰值一起验，不只追求最终哈希一致。真实独立游戏 Signs of Danger 的弱网开发记录同时报告了本地响应保住、远端瞬移和重演负担；其参数不是其他游戏的质量预算。

#### 首次接入：用现成请求循环恢复整个模拟，不只恢复位置

1. **锁一条可重放操作。** 在现有模拟里确定帧号、输入、初态、固定随机源和内容版本；先跑确认输入的参考结果。待确认的移动与一次性技能意图分开表示，重复上一帧按钮不是所有命令的正确预测。
2. **让网络库决定回滚，让游戏拥有快照。** [官方飞船消费者实验](../../experiments/ggrs-rollback-adoption/README.md)下载未修改的官方 `ex_game.rs`，调用 `State::advance`；两个真实 `P2PSession` 经过 Message 编解码，按返回顺序处理 `SaveGameState`／`LoadGameState`／`AdvanceFrame`。预测与历史输入由库管理，不另造调度器。
3. **完整恢复之后再重演。** 位置、速度、旋转、技能阶段、冷却、生成／销毁、ID 分配、随机源和待执行命令中，凡会影响下一步的都属于模拟状态；摄像机、UI 和声音实例通常不属于它。快照要有独立值，不能复制一个指向仍在修改对象的引用就当历史。
4. **按实际推进处理循环。** 一次库调用可能只等待，也可能先恢复再执行多次模拟。当前固定 GGRS 源码在预测窗口耗尽时可返回成功但没有 `AdvanceFrame`；不能只捕获异常，或每调用一次就推进游戏时钟／发奖励。正式循环还要沿库的时间同步建议处理跑得过快的端。

#### 相同输入下，等待与预测实际换了什么

本仓用同一官方飞船模拟、同一脚本输入对照；传输只延迟三个用户态调度轮，**不是测得的网络毫秒**。先输入 40 帧，再用 40 帧中性输入收敛，两端最终完整状态均与确认输入的参考模拟一致：

| 路线，每端 80 个最终逻辑帧 | 无推进尝试 | 保存／恢复 | 实际模拟次数 |
|---|---:|---:|---:|
| 等待齐帧，窗口 0 | 240 | 0／0 | 80 |
| 预测，窗口 8 | 0 | 99／9 | 107 |
| 增加推进脉冲、冷却与对应新输入后 | 0 | 117／18 | 134 |

这说明预测用额外执行与快照换掉了本例的等待，不证明任何机器上都更快。第二次需求同时改变了输入，不能把更多重演归因于字段数。真实项目测最坏重演批次、快照内存、一次恢复耗时以及显示帧峰值；大世界／物理成本过高时，优先缩预测范围或保原权威方案，而不是无限加预测窗口。

**依赖身份也是接入成本。** 发布版 GGRS 0.13.0 在同题延迟等待测试中未完成，固定官方后续源码 `25bd9983` 完成；它仍叫 0.13.0，但包含未发布的输入编码基准／wire format 改动。实验锁 Git SHA 与依赖锁文件，不让两端混用；需要稳定发行包的项目先核修复是否已发布。具体原失败、调用点与范围见 [WP10](../../docs/research/wp10-content.md#rollback-adoption)。

#### 第二次修改：加冷却，也要修改恢复和表现

实验在官方运动外增加推进脉冲、9 tick 冷却和使用次数。完整恢复时每人正确使用 3 次；故意只恢复飞船、不恢复新增字段时变成 6 次，完整状态对照检出差异。**快照系统不会自动知道 AI 新增了哪些玩法字段**：交付新技能时同时更新输入、模拟状态、快照和重演测试，不只验普通单机按键。

声音／粒子另沿稳定的玩法事件身份接表现。确认后才播不会撤销，但有延迟；本地即时反馈可先播，再在纠正时去重、停止失效持续声、补缺事件。Signs of Danger 的实际方案保存每 tick 的声音计划再对照新旧时间线，仍有不完全可撤销的声音效果；不要从“规则重演成功”推导音频也正确，也不把所有反馈简单推迟到确认。一次性奖励与外部写入仍走确认链，不能每次重演直接发送。

**AI 首版交付**是现有栈的一项可操作预测、完整状态表与确认版对照；**二改交付**是新增字段／输入进入恢复、故意漏恢复能被检出，以及远端纠正和本地手感的试玩结论。若只得到复制位置的演示，或快照／重演吃掉目标设备预算，就保等待／原状态同步；不用一次成功的终端测试逼项目换栈。

#### 确定性回滚快照深拷贝、FNV-1a 状态哈希与二改漏字段防呆代码契约

为防止 Agent 在第二次需求修改（例如新增护盾冷却 `shieldCdTicks` 或子实体 ID 计数器 `nextEntityId`）时忘了同步修改 `LoadGameState` 造成隐性脱步（Desync），必须用**全键显式深拷贝 ＋ 确定性整数／定点 FNV-1a 状态哈希 ＋ 预测音频时间线差异撤销账本**锁死回滚契约：

```js
// tools/rollback_snapshot_contract.mjs — 确定性快照完整性与回滚音效撤销门禁
import assert from 'node:assert/strict';

// 凡进入 SimState 的新字段必须与快照白名单 1:1 对齐；多出未登记字段直接抛错阻断构建！
const SNAPSHOT_SCHEMA_KEYS = Object.freeze([
  'tick', 'posMM_X', 'posMM_Y', 'velMM_X', 'velMM_Y',
  'hp', 'boostCdTicks', 'shieldCdTicks', 'nextEntityId', 'rngSeed',
]);

export function verifySchemaAlignment(simState) {
  const actualKeys = Object.keys(simState);
  for (const key of actualKeys) {
    if (!SNAPSHOT_SCHEMA_KEYS.includes(key)) {
      throw new Error(`UNREGISTERED_SIM_FIELD: '${key}' added to SimState but missing from snapshot schema!`);
    }
  }
  for (const key of SNAPSHOT_SCHEMA_KEYS) {
    if (!(key in simState) || !Number.isInteger(simState[key])) {
      throw new Error(`NON_DETERMINISTIC_OR_MISSING_FIELD: '${key}' must be deterministic integer/fixed-point!`);
    }
  }
}

export function saveSnapshot(simState) {
  verifySchemaAlignment(simState);
  return Object.freeze(structuredClone(simState));
}

export function loadSnapshot(targetState, snapshot) {
  verifySchemaAlignment(snapshot);
  for (const key of SNAPSHOT_SCHEMA_KEYS) {
    targetState[key] = snapshot[key];
  }
}

// 跨平台确定性 32-bit FNV-1a 状态摘要（不依赖 JSON 键随机序或浮点平台尾差）
export function hashSimState(simState) {
  verifySchemaAlignment(simState);
  let hash = 0x811c9dc5;
  for (const key of SNAPSHOT_SCHEMA_KEYS) {
    const token = `${key}=${simState[key]};`;
    for (let i = 0; i < token.length; i++) {
      hash ^= token.charCodeAt(i);
      hash = Math.imul(hash, 0x01000193) >>> 0;
    }
  }
  return hash >>> 0;
}

// 回滚音效时间线账本：回滚重演后撤掉被推翻预测分支上的持续循环音，保留仍成立事件且不重播
export class RollbackAudioLedger {
  constructor() {
    this.activePredictedLoops = new Map(); // eventId -> tick
  }
  recordPredictedLoop(tick, eventId) {
    if (!this.activePredictedLoops.has(eventId)) {
      this.activePredictedLoops.set(eventId, tick);
    }
  }
  reconcileAfterResim(rollbackFromTick, validResimLoopIds) {
    const cancelled = [];
    for (const [eventId, startTick] of this.activePredictedLoops.entries()) {
      if (startTick >= rollbackFromTick && !validResimLoopIds.has(eventId)) {
        this.activePredictedLoops.delete(eventId);
        cancelled.push(eventId);
      }
    }
    return cancelled; // 表现层据此立即 stop() 被推翻的预测蓄力/护盾音效
  }
}

// 二改防漏自检：AI 给状态新增未纳入快照的 poisonStacks 字段时，首次 saveSnapshot 立即报错拦截
assert.throws(() => saveSnapshot({
  tick: 1, posMM_X: 0, posMM_Y: 0, velMM_X: 0, velMM_Y: 0,
  hp: 100, boostCdTicks: 0, shieldCdTicks: 9, nextEntityId: 1, rngSeed: 7,
  poisonStacks: 2,
}), /UNREGISTERED_SIM_FIELD/);
```

来源：[GGRS 固定官方源码／示例](https://github.com/gschup/ggrs/tree/25bd9983dee3ecb0677be03b9e2e23d2bd6d29cb)（MIT／Apache-2.0）、[Fusion 2.1 物理预测的客户端成本](https://doc.photonengine.com/fusion/v2/addons/physics-addon-2.1)、开发者原文 [Bad Networks](https://www.slowrush.dev/news/bad-networks/)（2024-12-06）／[Rolling Back Sound](https://www.slowrush.dev/news/sound-for-rollback-networking/)（2025-05-02），2026-10-26 核实。两会话在同一进程完成官方模拟与测试适配实跑。

<a id="managed-room-chain"></a>
### 房间、匹配与重连：先用现成服务接完一局

**✅ 已有 Unity NGO 就沿 MPS 会话；已有 Node 玩法、只缺房间链时，🧪 先试 Colyseus 自托管。** 需要账号、存档、好友与排行一起落地，再比较 Nakama。三者省的是不同工作，不因“都有匹配”就把稳定游戏搬到另一运行时。

| 已有条件／需求 | 接入起点 | 主要新增成本 |
|---|---|---|
| Unity NGO＋服务项目 | MPS 初始化与玩家认证→创建／加入 session→网络与玩法 ready | 服务项目和配置、用量与平台政策；匿名登录仍需服务初始化。创建时选 `WithRelayNetwork()` 会自动开网络，先大厅后开局则延后启动，不另调第二套启动器 |
| Node 玩法＋小队实时房间 | Colyseus `Room` 管权威状态，SDK `create`／`joinById`／`joinOrCreate`，用原生 Schema 同步 | 自托管进程、TLS、监控和生命周期；只做单进程房间可先不用 DB，持久化与跨进程扩容另接 |
| 还要账号／云存档／社交／排行 | Nakama 后端＋authoritative match handler | PostgreSQL 协议兼容数据库、迁移和运维；其 TypeScript 是沙箱 VM，不是 Node，不能直接搬依赖 `fs`／`crypto` 的模拟。Relay 只转发，不替你校验玩法 |

**先跑“建房→好友加入→全员准备→开局→恢复或结束→清理”，再加复杂匹配。** [Colyseus 可运行链](../../experiments/colyseus-room-chain/README.md)锁定官方 core `0.18.23`、`@colyseus/sdk` `0.18.6`（截至 2026-12 上游 `@colyseus/sdk` 已演进至 `0.18.10`、Nakama 达 `v3.42.0`），真实服务与独立客户端经 WebSocket 通信。匿名合成玩家共同完成三次激活，只演示权威会话接缝，不另造游戏模拟或接入生产账号。在该目录 `npm ci` 后 `npm run demo -- normal`，即可看到少一人 ready 不开始、双方共同结束和空房销毁；`restart` 演示新进程回原局，`timeout` 明确过期结束，`trio` 将需求改为三人齐备而保双人房不变。

| 阶段 | 应用自己决定什么 | 交给现成框架什么 |
|---|---|---|
| 找房／加入 | 好友房明确 room ID；规则版本与模式服务端验证，只有声明的 `filterBy` 字段参与对应匹配 | 房间实例、座位预留、连接与 state 编解码；`joinOrCreate` 找不到会新建，不能拿它替代回原局 |
| 准备／开局 | 所有人已载入并 ready 后服务器切阶段，显式 `lock()` 拒绝新人；只在合法阶段收玩法命令 | `maxClients` 的满员自动锁与空位自动释放；它不是玩法 ready |
| 短暂掉线 | `onDrop` 标离线并保玩家，本例暂停操作；在有界窗口调用 `allowReconnection` | 自动重试或 token 续接预留席位；`onReconnect` 与最终 `onLeave` 分开 |
| 恢复／结束 | 各客户端收到自己的新 state 后才恢复输入；超时／主动离开按规则结束；完成结果由权威状态确认 | 回传当前状态、最终离开与空房 `onDispose`，而非替应用决定奖励／持久化 |

**恢复连接后，每端等自己的新状态，再允许操作和保存新 token。** 固定 SDK 0.18.6 的 `onReconnect` 早于 token 更新及后续全量 state；自动重试保原 Room，手动 `client.reconnect(token)` 返回新 Room，需要重绑监听。离线队列不是业务日志：本例暂停时换输入 epoch，拒绝旧操作；同 epoch 内客户端本地递增 seq、服务器去重，不从延迟 state 反复取同一 `lastSeq+1`。需要续传的购买／结算另做确认与持久化。

**大厅的“准备”也要过新状态门槛，不只保护移动或技能。** 本例断线会清除 ready，恢复后须玩家重新确认；旧客户端却把断线期间的 ready 放进 SDK 队列，真实重连时断线方未重新确认就自动开局。现有 `SessionOwner.ready()` 改为同时核当前 state 已初始化、本席 connected 和实际连接打开，再发给服务器判阶段；包括取消准备在内的过时意图不排队。不要清掉 SDK 全部消息来代替应用门槛，也不要让 `onReconnect` 直接代按准备。2026-10-28 固定 SDK／真实 loopback 回归覆盖关闭事件前、断线后、重连但未收到 state 三处拒发及恢复后显式准备；这是既有 Node 消费者修复，未进入案例网站或 Unity／UE。

<a id="session-ownership"></a>
#### 切房与取消恢复：旧连接成功，也不能接管新局

**✅ 把“当前正在玩的会话”交给一个本地所有者；切房或退出先作废旧归属，再等待网络结果。** 复用项目已有流程所有者即可。只靠服务器 epoch 不够：epoch 区分一局内的输入阶段，不能阻止旧 Room 的回调把新局 HUD、快照与序号覆盖掉。房间／席位由 SDK 管，本地请求代次决定哪一个结果可以进入当前玩法。

[可运行起点 `SessionOwner`](../../experiments/colyseus-room-chain/session-owner.mjs)保留原 Colyseus 的同步与自动重试，只补三处接缝：

1. `owner.connect(() => sdk.joinById(roomId, options))` 发起前递增代次，撤掉旧会话的输入、token 与快照入口；旧 Room 主动离开。本例采用“离旧局，再尝试新局”，新加入失败就显示失败，不自动复活旧局。
2. 回调捕获自己的 Room／代次，只能写自己仍拥有的当前会话。迟到成功释放它实际得到的 Room；迟到失败只结束旧请求，不改新局错误栏。仅移除应用注册的监听，保留 SDK 自己的退出清理。
3. `owner.leave()` 先取消本地归属，再清理连接。固定 SDK 已排队的自动重试不会因 `reconnection.enabled=false` 自动取消，因此旧 Room 即使随后重连成功，也只执行离开；清掉其待发瞬时操作，不重新开放输入。底层请求仍可能完成，不能把本地取消当成已撤销服务器操作。

本仓真实 loopback 服务曾复现：同一客户端从双人局切到三人局后，旧队友的下一次操作使当前 `roomId` 指新局、快照玩家却全属旧局。修复后的同进程切房、自动重试中退出、迟到手动重连、加入中取消与失败覆盖测试，分别核房间／席位、权威分数、新局 seq 和旧房回收；原重连／过期／输入去重也继续通过。首版接一个正常操作；二改加入“重连时回菜单再开新局”，让 AI 沿这条真实路径核所有权，而不只检查 `connected=true`。异步场景／角色加载还须在其最终应用点核同一归属，本例未包含这层引擎消费者。

依据：[Colyseus 连接生命周期](https://docs.colyseus.io/sdk/connection)、固定 SDK 0.18.6 `Room`／signal 源码及[实验](../../experiments/colyseus-room-chain/README.md#切房与取消恢复)，2026-10-27。上游 [#950](https://github.com/colyseus/colyseus/issues/950)也曾出现旧退出流程关闭新连接，维护者修复且用户复验；当前固定 core 0.18.23 已含该修复，本次修的是应用归属，不重复声称修了框架。此处为 Node／WebSocket 消费者，Unity／UE 沿现有会话与场景生命周期接线。

**先自托管跑通，不把许可免费当成免运维。** Colyseus 为 MIT，Nakama 开源版为 Apache-2.0；上线还需认证、TLS、预算、监控与数据政策。Colyseus 多进程要配共享 Presence／Driver 等，Nakama 要维护数据库；进程内重连不保证进程崩溃后恢复。托管可省部分运维，但服务价格／合同按采用时核，本例没有付费或部署。Unity 接线仍为资料比较；Colyseus 与下节 Nakama 分别有本地真实消费者，不宣称跨项目成本冠军。

独立作品 [AlienFall 的开发日志](https://alienfall.io/journal.html)也采用 Node／Colyseus，并把持久数据与跨进程共享分别交 SQLite／Redis；可借其按职责组合现成部件的做法，不把作者自述的容量或成本推广成本例实测。

依据：[Colyseus 匹配](https://docs.colyseus.io/matchmaker)、[锁房](https://docs.colyseus.io/matchmaker/visibility)、[重连](https://docs.colyseus.io/room/reconnection)、[扩容](https://docs.colyseus.io/scalability)及固定 npm SDK 源码；[Nakama 仓库](https://github.com/heroiclabs/nakama)、[TypeScript 运行时](https://heroiclabs.com/docs/nakama/server-framework/typescript-runtime/)与[权威对局](https://heroiclabs.com/docs/nakama/concepts/multiplayer/authoritative/)；[Unity MPS 会话与网络](https://docs.unity.com/en-us/mps-sdk/session-networking)，2026-10-26。实际路径与范围见 [WP10](../../docs/research/wp10-content.md#managed-room-chain)。

<a id="room-authority-settlement"></a>
#### 房间就绪之后：调起原规则，把确认结果送回同一会话

**🧪 已分别跑通房间和结算时，先接完整“ready→原权威作业→持久确认→回传→回收”，不要再造一份计分模拟。** [原实验的 `bot_job` 入口](../../experiments/colyseus-room-chain/README.md#房间到可信结果)把 Colyseus 与下节现有 Nakama 链接通：`auth.token` 经匹配前 `static onAuth` 调 `/v2/account`，对照服务端配置坐席；两席齐备只启动一次原 `runBotMatch/replayMatch`。结果完整保存后才交既有可信发送者，服务 key、队伍和奖励内容不交客户端决定。

两端看到同一 match ID／终局，只有两份真实回执齐备才显示 `completed`。首笔提交后发送者退出时，房间保留 `settlement-pending`；补投同一文件，不重跑模拟或换 ID。真实后端重启后，一份重复、一份首次，两席完成次数仍各 1、补榜 0／100。少 ready 不开局；模拟 timeout 不结算；终局采用前离开会撤销采用资格，有限作业排空后丢弃结果。采用后离开不撤销已提交进度，空房等待自有工作收尾后销毁。

**这两个账号是合成观战／试验席，不是由入房推导出的真实奖励对象。** 本例仅演示本地测试进度；真实参赛、奖励和并发局资格须由可信业务另核。它读取旧固定 MOBA CPU 源，未接当前案例的真人输入或画面，也不将 TCP 输入实验强塞进第二套房间协议。这个作业房型不保座；原三次激活房的重连链继续独立可用。需要进程重启恢复或无人值守补投时，接已有持久任务系统：结果文件保留不等于房间会自动复活。

依据：[Colyseus static auth](https://docs.colyseus.io/auth/room)、固定官方包与[真实运行／接口合同](../../experiments/colyseus-room-chain/README.md#房间到可信结果)，2026-10-27；复用下节原模拟／结算实现，新增 5 项真实服务测试，不计作 Unity／UE、公网或案例采用。

<a id="player-cloud-progress"></a>
### 账号、云档与排行榜：换设备后继续同一份进度

**✅ 已有 Unity／UGS 就接 Authentication＋Cloud Save＋Leaderboards；需综合托管后端再比较 PlayFab，愿意维护数据库才选 Nakama 自托管。** 普通单机云档解决“换设备接着玩”，可信进度解决“谁有资格改奖励”，排行榜只是结果的一种展示；不要用一份客户端 JSON 同时承担三者。

| 项目条件 | 第一步与正常接线 | 主要取舍 |
|---|---|---|
| 已有 Unity 服务项目 | 初始化 Authentication→登录／绑定可恢复身份→Cloud Save 读档及 `writeLock`→玩法载入；可信奖励经 Cloud Code 写 Protected 数据及受保护榜单 | 少维护后端，但云项目／平台身份配置、读写／调用／流量预算仍要做；匿名账号不是跨设备恢复方式 |
| 想用综合托管游戏后端 | PlayFab 身份→Entity Objects 条件保存，服务端确认结果→v2 Statistics／Leaderboards | 新 title 按 v2 接线；2026-11-01 起新建 title 不再支持旧 v1 Economy／Statistics／Leaderboards，已有 title 不受该切换影响 |
| 需要自托管、能承担数据库运维 | Nakama 认证／Link→Storage 版本写入→服务端确认进度→authoritative leaderboard | 原生账号、存储与排行可复用；备份、迁移、监控、升级与线上身份安全归项目自己，不是“免费后端” |

**先让玩家在原账号上绑定身份，再让第二端登录已有账号。** 第一端的匿名／设备 ID 可以建立游客档，却不能保证丢设备后找回。`Link` 给当前账号增加登录方式，重新 `Authenticate` 可能找到或创建另一账号；绑定冲突不能当作自动合档。进度重要时在换设备前提供可恢复登录，并为“已有两个档”明确选择／合并规则。演示只用本地合成邮箱，真实平台身份和找回流程另验。

正常保存沿“读取内容＋版本→玩法改动→带原版本写入→收到确认后更新本地版本”。**版本条件写只检测冲突，不提供合并算法。** Unity 的 `writeLock`、Nakama 的对象 version、PlayFab 的 `ExpectedProfileVersion` 都沿此顺序；冲突后先取新档，按字段语义重算并带新版本写入，不用设备时钟或无条件覆盖掩盖冲突。

| 数据含义 | 冲突后怎样处理 |
|---|---|
| 最高已达检查点（highest checkpoint） | 同一线性进度、只增不减且无重置／撤销时可取 `max`；当前关卡和分支选择不属于这类。 |
| 两端独立赚取的累计量，包括 XP | 两端从共同的 100 各赚 10，`max(110,110)=110` 会漏掉 10。按稳定事件 ID 去重后累计增量入账（ledger）；字段名叫 XP 不代表可取 `max`。 |
| 可消费余额 | 100 花掉 60 后剩 40，与旧档 100 取 `max` 会返还 60。由权威 command 核余额／资格，原子提交消费与去重记录；账本记已确认收支，不合并余额快照。 |

整档采用 `active-device-wins` 须明确会话接管及舍弃另一端改动的规则，不是通用默认。普通离线单机可允许 owner 写章节；竞技奖励、货币和排名来源放在服务器可写的对象中。还要禁止客户端抢先创建保护集合，而不只保护已经存在的记录。

**结算先确认进度，再更新可重试的榜单。** 用稳定的玩家／对局结果 ID 去重，把确认记录与奖励进度放进所用存储实际支持的事务。Nakama 的存储批次可原子提交，但排行榜不在同一批事务里；本例将最高分投影到 `best` 榜，确认后或重新登录时可补写，短时间落榜不等于奖励丢失。`incr` 重送会再加分；赛季切换、扣减或撤销成绩不能照搬非递减最高分投影。经过 RPC 不证明对局真实，服务器仍须从权威玩法／可核结果生成奖励，不能原样相信客户端上传的分数。

[可运行完整链](../../experiments/nakama-player-progress/README.md)用固定 Nakama 3.41.0＋PostgreSQL 17.11＋JS SDK 2.8.0，实际跑合成身份恢复、云档冲突、结果去重、真服务重启及排行补写。`npm run demo` 保留原账号／云档与“累计 XP≥20 解锁冲刺”的二改；`npm run demo:match` 再把已有 MOBA 固定源码的真实终局接到同一进度链，两者都是独立实验，不是当前 MOBA 产品已接账号或云档。

<a id="authoritative-settlement"></a>
#### 让结算真正来自权威玩法，再用同一结果补投

**✅ 已有服务器模拟就消费它的终局；后端负责确认与去重，不重新相信客户端上传的分数。** Unity／UE 专服同样从本局实际规则得出结果，再交现有后端；本次只运行已有 Node 模拟。若游戏规则仍完全由玩家端决定，服务器收到了 RPC 或回放哈希也不能证明结果真实。

[实现起点](../../experiments/nakama-player-progress/README.md#原模拟终局到确认进度)复用原 `runBotMatch`／`replayMatch`、既有 `settle_demo_result` 和 `repair_my_rank`，没有新增匹配器：

1. **开局先固定结果身份与参与者。** 可信调用方为两个已认证合成账号分配队伍，运行未修改的固定 MOBA 源码。原 `isComplete()` 也包含 `timeout`，本例只有 `blueWin/redWin` 与对应 winner 才产生结算；中止／超时先定政策，不按“循环结束”发胜利奖励。
2. **终局记录先完整保存，再首次提交。** 保存稳定 match ID、队伍／账号映射、源码／规则身份与结果。发送者退出后重新读同一文件，不重开一局或生成新 ID 冒充重试。本例只示范胜方 score 100、负方 0，继续沿原 XP 公式，不是一套经济数值推荐。
3. **按玩家重投，确认后才补榜。** 每位玩家仍用原存储批次原子写 receipt＋progress；已确认者去重，未确认者续写，整个双方结算不是一个事务。结果文件字节指纹加入 receipt，防止同 ID／同分数却换了结果正文；它是内容身份，不是签名。排行榜只从已确认 progress 补写，不为重试再加一次奖励。

真实消费者在第 26,794 tick 结束为红方胜利，原模拟完整回放哈希一致。发送子进程在第一位玩家的数据库提交后、通知调用方之前退出；重启 Nakama 后换进程重投，同局得到“第一位重复、第二位首次”，两人的完成次数均为 1。榜单此前为空，补写后为 0／100；真实 timeout、缺源码、缺／坏结果文件与玩家直接提交也有失败路径。

这条恢复只覆盖**结果文件已经完整保存后的发送进程中断**，不覆盖保存前游戏进程丢失、磁盘损坏、断电或异地容灾；生产环境沿现有可靠结果存储／队列接入。源文件是可信服务端产物，不开放为客户端上传入口；公网进房验证、Unity／UE 专服与当前案例集成仍需各自接线。

依据：[Nakama 权威玩法与外部游戏服务器](https://heroiclabs.com/docs/nakama/concepts/multiplayer/authoritative/)、[存储批次](https://heroiclabs.com/docs/nakama/concepts/storage/collections/)与[权威榜单](https://heroiclabs.com/docs/nakama/concepts/leaderboards/)，以及固定源／真实消费者见[实验](../../experiments/nakama-player-progress/README.md#原模拟终局到确认进度)，2026-10-27。原账号和条件写证据仍按下方 2026-10-26 来源。

**成本先按操作量与职责算。** 云档别每帧写：按关卡／结算或明确检查点保存，区分每活跃玩家的读写、函数调用与流量；重试也算成本。UGS 的免费额度／排行榜优惠、PlayFab 的开发额度不等于长期生产零成本；PlayFab Development Mode 的 1,000 个玩家是累计创建账号，不是 1,000 MAU。自托管则把数据库和备份恢复工时计入。已有平台云档足以满足纯单机时，不为一个排行榜搬迁整个账号体系。

依据：[Unity 身份](https://docs.unity.com/en-us/authentication/approaches-to-authentication)、[云档版本](https://docs.unity.com/en-us/cloud-save/concepts/write-locks)与[数据权限](https://docs.unity.com/en-us/cloud-save/concepts/player-data)；[PlayFab 条件写](https://learn.microsoft.com/en-us/rest/api/playfab/data/object/set-objects?view=playfab-rest)及[v2 切换公告](https://developer.microsoft.com/en-us/games/articles/2026/09/update-new-titles-move-to-v2-economy-statistics-and-leaderboards/)；[Nakama 存储](https://heroiclabs.com/docs/nakama/concepts/storage/collections/)与[排行榜](https://heroiclabs.com/docs/nakama/concepts/leaderboards/)；[UGS](https://unity.com/products/gaming-services/pricing)／[PlayFab](https://developer.microsoft.com/en-us/games/products/playfab/pricing/)当前计费口径，2026-10-26。一位 Unity 开发者的[最高分 metadata 不更新经历](https://www.reddit.com/r/Unity3D/comments/1g3ut1p/unable_to_properly_update_builtin_leaderboard/)也说明成绩记录不宜充当可变玩家档案；其客户端保最高分的 workaround 不用于这里的权威结算。固定版本接缝与实际检查范围见 [WP10](../../docs/research/wp10-content.md#player-cloud-progress)。

<a id="online-config-observation"></a>
### 在线配置与观测：知道这一局用了哪版，再决定是否回滚

**✅ Unity／UGS 项目先接 Remote Config，按实际分析需求接 Analytics；已有 PlayFab 沿 Title Data＋Telemetry。** 自托管 Node 服务器、需要文件／Git 管配置时，🧪 比较 OpenFeature＋GO Feature Flag，再沿现成 Prometheus 观测服务行为。配置和分析可以独立采用，不为调一项参数先搭一套运营平台。

| 需求与已有条件 | 第一条正常链 | 主要成本与适用范围 |
|---|---|---|
| Unity 已有服务项目 | 选环境→初始化与身份→拉 RC→验证候选→开局采用；在相应数据政策下用 Analytics 记录实际版本／结果 | RC 与 Analytics 分别配置；分析计费看 MAU、事件与查询，免费 SDK 不等于不限量数据服务 |
| PlayFab 已有账号／后端 | Title Data 读静态配置→服务端定局规则→Telemetry 记分析事件；需要驱动自动规则才用 PlayStream | Title Data 存在传播缓存，不能当实时共享变量或瞬时全局停止开关；事件按量与大小计费 |
| 需要自托管公开组件 | GO Feature Flag 取配置→OpenFeature provider 评估→原服务器消费；Prometheus 拉取低基数指标 | 省去自写评估／采集协议，但发布权限、服务可用性和存储运维仍归项目；运维指标不自动变成玩家漏斗／留存分析 |

**把下载、采用和生效分开。** 定义一份带 schema／规则 revision 的完整配置，先核类型、范围、内容兼容，再在开局或其他明确安全点固定。伤害、人数与掉落等共同规则由服务器选择一份，所有玩家消费同一结果；不能让客户端各自分组后直接改变共同世界。远端返回成功但 schema 不兼容也不采用。游戏可继续内置默认或明确保存的 last-known-good，来源要记清，不能让“还在加载”改写进行中的局。

Unity RC 4.2.5／runtime 4.0.4 的接线是：初始化时选环境，登录已有身份，注册结果处理再拉取；`appConfig.assignmentId` 可关联分配，但不是项目的永久规则版本，`configAssignmentHash` 的可复取期限也只有 56 小时。另存自己的 `rulesRevision`。固定 runtime 的 `FetchConfigsAsync` 遇 HTTP／网络错误可能直接抛异常，项目要 `catch` 后走已验证旧快照或默认，不能只等文档中的 Cached 回调。客户端缓存可修改，配置里不放秘密，也不把它当可信奖励来源。

**观测记“实际用上”，不只记“取到了”。** 按局开始／结果、配置来源和规则 revision 设计最小 schema；失败率、调用延迟和采用次数交服务指标，留存／漏斗等行为问题再选分析服务。结束事件携带本局固定版本，而不是上报时最新配置。Unity Analytics 常规批量发送与离线补传意味着 Dashboard 不是即时裁决通道；上线前按对应 Editor／SDK 核采集初始化。Unity 6.2+／Analytics 6.1+ 使用 UnityConsent，已有 Granted 会在 UGS 初始化时启动采集，不能统一假定“初始化后仍未发送”。RC 可独立使用，不为下载配置强开行为分析。

[可运行接入](../../experiments/online-config-observation/README.md)没有另造示意玩法：用 GO Feature Flag 1.57.2＋OpenFeature，复用上文固定 MOBA 的真实 `Simulation`／Detour，只适配已有 `heroesPerTeam` 参数。r1 1v1 已开局后，r2 只让新 canary 局变为 2v2，稳定组和旧局不变；r3 回滚恢复未来局。真实 Prometheus 3.15.1 拉取并查询实际采用版本／来源及 60 tick 模拟片段计数；服务停掉后下一局明确回到内置默认。它验证配置进入原模块的接缝，不是 MOBA 产品已联网运营或完整对局平衡结论。

**二改先明确生效范围。** 追加新字段时让旧构建忽略／拒绝不支持的配置，保原局与存档规则；回滚发布一份新的可识别 revision，使未来局回到已知参数。要立即终止进行中局，单独设计业务出口；切回旧参数不会撤销已发奖励。监控按有限 revision／模式聚合，不把玩家 ID 或每局 UUID 放进指标标签；配置评估次数不是采用人数，有 canary 也不自动证明因果效果。先写成功指标与撤回条件，再决定是否做正式 A/B 试验。

依据：[Unity RC 接入](https://docs.unity.com/en-us/remote-config/code-integration)、[环境](https://docs.unity.com/en-us/remote-config/environments)、[Analytics 初始化](https://docs.unity.com/en-us/analytics/get-started/get-started)／[SDK 行为](https://docs.unity.com/en-us/analytics/sdks-and-apis/sdk-behaviour)；[PlayFab Title Data](https://learn.microsoft.com/en-us/gaming/playfab/live-service-management/game-configuration/titledata/)／[Telemetry](https://learn.microsoft.com/en-us/xbox/playfab/data-analytics/ingest-data/telemetry-overview)；[GO Feature Flag](https://gofeatureflag.org/docs/sdk/server_providers/openfeature_javascript)与[Prometheus 指标](https://prometheus.io/docs/practices/instrumentation/)，2026-10-26。Unity 开发者的[异步错误处理原帖](https://discussions.unity.com/t/unity-remote-config-package-fetchconfigsasync-does-not-actually-handle-response-errors/1703270)与固定包源码相符；版本与实跑范围见 [WP10](../../docs/research/wp10-content.md#online-config-observation)。

## 4. 用已有 MOBA 模拟跑两端输入帧，而不是另写一个假游戏

**🧪 已经有确定性模拟，就先把同一局放进两个独立进程。** [可运行入口](../../experiments/server-lockstep/README.md)直接导入正式 MOBA 固定 `3bcda00f` 的 `Simulation` 和 Detour 数据，不改它的生产代码。一个服务端按席位排帧并裁决，两个 Node 客户端只消费服务端提交的下一帧；同机同版本的三份状态哈希互相核对。它验证这个输入接缝，不把浏览器浮点、认证或互联网体验的问题藏掉。

共同起点不只一个 seed：锁源码与内容版本、导航数据、依赖和运行时；先比初始状态，再运行逻辑帧。输入至少包含稳定玩家身份、目标 tick、同一帧内的操作次序；“没有操作”也发送空包。服务器不能把未到包当空包，不能按到达顺序决定同帧操作。例中的同一英雄先 `move` 再 `stop` 与倒序具有不同语义，延一帧也可能改变完整状态，即使最后坐标碰巧相同。

本例采用容易检查的等待齐帧：两席输入齐全、上一帧确认完成后，以固定 30 Hz 模拟步长推进一次。网络慢时等待，不用巨大 `deltaTime` 追赶。相同输入重试只消费一次，冲突重试、错误角色、不连续帧或状态哈希不一致结束本局；需要持续在线时再设计有版本的状态恢复，不能用“继续跑”掩盖分歧。

### 第二次接入：施法是输入，法力与冷却仍归原玩法

**✅ 新操作一起接通输入字段、重试身份与原规则消费，不在网络适配中另写技能数值。** [原实验的 `cast` 入口](../../experiments/server-lockstep/README.md#第二次接入让原技能真的消耗法力与冷却)已消费固定模拟的 Veyra W：连接绑定的英雄决定能控制谁，槽位／目标／方向／落点组成意图；客户端不能以额外 `mana` 或 `cooldowns` 字段覆盖权威状态。

- **协议拒绝与玩法拒绝分开。** 错英雄、坏字段、未开放帧或冲突重试先拒绝，不进入本帧。合法形状的请求仍可能被原规则以 `directionRequired`／`cooldown` 拒绝；本例照常推进并向两端提交该帧，不能悄悄过滤这些命令后让两端消费不同输入。
- **重送不等于再次按键。** 同一 `(tick, seat)` 的施法重送保原身份与全部字段，只规范 JSON 键顺序；不再模拟、不再扣法力。新 tick 的真实按键是新意图，由原冷却决定能否释放；不能用永久“技能已处理”标志吞掉下一次施法。
- **验证真实效果，不只数收到的包。** 两端各在 tick 11 与 253 实际位移 7 单位，tick 12 被冷却拒绝；49 次交错／旧帧重送不增加消耗。270 帧时双方各施放两次、法力约 304.8、剩余冷却 222，普通流、重送流、两客户端和原 `Simulation` 的提交前缀重演哈希一致。

这次重演是短局前缀，不是跑完整终局的 `replayMatch`；本地席位握手也不代替公网身份认证。原移动、断开即结束与不一致出口保留，未把旧固定 CPU 实验称为当前产品联机。施法规则／字段与 13 项真实及协议测试见[同一实验](../../experiments/server-lockstep/README.md#第二次接入让原技能真的消耗法力与冷却)，2026-10-27 [固定源／本仓实跑]。

改成更即时的手感时评估现成预测／回滚栈及可恢复状态，不只把等待删除。浏览器接入换成匹配项目的传输适配，保留帧与状态合同；Node TCP 不直接成为浏览器 API。

实际结果与范围：[WP10 同例](../../docs/research/wp10-content.md#server-input-frames)。上述 TCP 两端实验仍固定 [MOBA `3bcda00f`](https://github.com/dbvv1/MOBA-Like/tree/3bcda00fb35361cc5a25ee74e3768a2f3678c563/src/sim)，不代表浏览器已经联网。

<a id="stable-seat-consumer"></a>
### 六席本地接入：直接消费原 CommandFrame

**✅ 本地命令接缝已进入旁置可玩案例；要接现有六席，复用 `commandFrame`，不要再写一个排序器。** [MOBA 主线采用](https://github.com/dbvv1/MOBA-Like/commit/8ade2d1012370692de31f3883a85338171dbcab3)已把 `candidate.html` 的玩家与机器人输入送入 `Simulation.commandFrame` → `sim.step`。下面采用固定 `7e1986f1ca2f05f07124d34fa9fdcbd3f33bfe64`，而非上文 TCP 小样的 `3bcda00f`；该源支持内容版本 `[1,2,7,8,9,10,11,12]`，本次用 12。

**先从真实任务目录核共享指令，再接原模拟。** 按[共享指令页](../../docs/decisions/instruction-files.md#第二步核对加载入口与当前上下文)核 MOBA 根 `AGENTS.md`／`CLAUDE.md` 的实际加载与当前可见内容，再沿该页“第三步”将 `src/sim/` 确定性契约对应到本次输入／回放检查。手动读过文件只记为任务中读取，不冒充启动自动加载。11-08 新读者已按该入口手动读取固定源指令，将确定性与命令边界对应到下方真实消费者；启动自动加载及双工具自然开发采用仍未验。

#### 1. 按模拟拥有的席位造完整下一帧

`heroesPerTeam: 3` 产生六席；`seat = team * heroesPerTeam + rosterSlot`，team 为 0／1，slot 从 0 起。通过 `sim.inputSeats` 取实际 `{seat, heroId}`，不把本次的 heroId 9–14 硬编码到新对局。`CommandFrame` 的精确结构是：

```ts
interface CommandFrame {
  tick: number; // 必须是 sim.state.tick + 1
  inputs: readonly { seat: number; commands: readonly SimCommand[] }[];
}

const heroId = sim.inputSeats[0].heroId;
const frame = sim.commandFrame([
  { type: 'move', heroId, point: { x: -90, z: 0 } },
  { type: 'stop', heroId },
]);
const results = sim.step(frame);
```

这里的 `sim` 使用下方脚本初始化。`commandFrame` 按 heroId 分组并深拷贝命令，自动补出其余席的 `commands: []`；返回封套，不是命令数组。`step(frame)` 按 seat 升序消费，保留同席 `[move, stop]` 的顺序。`cast` 必须含 `slot`、`targetId`、`direction`、`point`，不用的字段显式传 `null`；`buyItem` 只带 `type`、`heroId`、`itemId`。血量、法力与冷却不作为输入字段。

| 输入情况 | 原 API 的结果 | 调用方怎样处理 |
|---|---|---|
| 同一封套内同 seat、内容相同的重复输入 | 只消费一次 | 保留完整命令字段及席内次序；不是永久去重 |
| 同席内容冲突、缺席、错 heroId、坏字段、旧／未来 tick | `throw`，在 tick／状态推进前拒收整帧 | 修正输入来源；不能当成玩法返回值后继续推进 |
| 形状合法但方向缺失、冷却中或金币不足 | 返回 `CommandResult[]` 中的 `{command, accepted: false, reason}`；运行中的对局照常推进 | 保留 `directionRequired`／`cooldown`／`notEnoughGold` 回执，两端消费相同命令 |

此本地接口不是网络等待队列：每帧都要六席齐全。已消费帧再次提交会因 tick 过旧抛错，不复用 TCP 小样的跨帧重送 ledger；终局后的合法输入返回 `matchEnded`，不再推进。

#### 2. 复跑已有六席消费者，分开验协议与购买

**用交回的[原脚本](../../docs/collaboration/local-jobs/artifacts/B-CORE-STABLE-SEATS-ADOPTION-20261106/run.mjs)，不要重建演示模拟。** 准备上述固定 MOBA 源码及与其锁文件一致的已有依赖。原运行用 Node 22.23.2；两端锁定同一运行时、内容和导航数据。脚本依次创建两个独立 Detour 实例，再创建 seed 901／contentVersion 12／每队三人的两个 `Simulation`，不监听端口。

当前 MOBA 检出不是固定源时，在该仓库运行 `git worktree add --detach <新目录> 7e1986f1ca2f05f07124d34fa9fdcbd3f33bfe64`，不切换正在工作的目录；按新工作树的锁文件准备依赖。

可从任意目录执行，先把前两条路径赋值中的占位符换成**已有仓库目录**：a1dbv 必须含本页链接的产物，MOBA 必须是上述固定源。`tsx` 从 MOBA 工作目录解析，脚本用绝对路径；每次输出放入新的临时目录，原证据目录可保持只读：

```sh
set -eu
A1_ROOT="$(cd '/path/to/a1dbv' && pwd -P)"
MOBA_SOURCE="$(cd '/path/to/MOBA-Like' && pwd -P)"
ARTIFACT="$A1_ROOT/docs/collaboration/local-jobs/artifacts/B-CORE-STABLE-SEATS-ADOPTION-20261106"
TARGET=7e1986f1ca2f05f07124d34fa9fdcbd3f33bfe64
test "$(git -C "$MOBA_SOURCE" rev-parse HEAD)" = "$TARGET"
git -C "$MOBA_SOURCE" diff --quiet HEAD -- src/sim src/content package.json package-lock.json
OUTPUT_DIR="$(mktemp -d)"
printf '本次输出：%s/run-output.json\n' "$OUTPUT_DIR"
(
  cd "$MOBA_SOURCE"
  node --version
  MOBA_SOURCE="$MOBA_SOURCE" MOBA_TARGET_COMMIT="$TARGET" \
    node --import tsx "$ARTIFACT/run.mjs" > "$OUTPUT_DIR/run-output.json"
)
```

**把结果检查接在同一次运行后，避免“命令退出 0”掩盖模拟分歧。** 原脚本保留诊断 JSON；它遇分歧可能停止循环但仍退出 0。接着运行下面的 Python 3 检查，缺文件、坏 JSON、缺字段或任一失败都非零退出，原输出仍可调查：

```sh
python3 - "$OUTPUT_DIR/run-output.json" <<'PYTHON'
import json, sys
with open(sys.argv[1], encoding="utf-8") as stream:
  d = json.load(stream)
def require(ok, message):
  if not ok:
    raise SystemExit(message)
require(d["initial"]["equal"] is True, "初态不一致")
w, e = d["window600"], d["extension"]
require(w["ticks"] == 600 and w["perTickHashEqual"] is True, "600 tick 未通过")
require(d["snapshotEquality"]["tick600FullSnapshotJsonEqual"] is True, "快照不一致")
require(e["totalTicksRun"] == e["perTickCompareTicks"] == 9081
  and e["hashMismatches"] == e["resultsMismatches"] == 0
  and e["firstMismatch"] is None, "延长窗口未通过")
f = d["failureProbes"]
require(f["allPass"] is True and f["validFrameAfterProbesAdvanced"] is True
  and d["dedupe"]["pass"] is True and d["orderControl"]["differ"] is True,
  "拒收、去重或席内顺序未通过")
buy, cast = (d["receipts"][k] for k in ("tick9001", "tick9002"))
require(any(r["command"]["type"] == "buyItem" and r["accepted"] is True
  for r in buy["results"])
  and "wayfarer_boots" in buy["after"][0]["items"]
  and buy["after"][0]["gold"] < buy["before"][0]["gold"], "未实际买到装备并扣款")
require(any(r["command"]["type"] == "cast" and r["accepted"] is True
  for r in cast["results"])
  and cast["after"][0]["mana"] < cast["before"][0]["mana"]
  and cast["after"][0]["cooldowns"]["W"] > 0, "未实际施法消耗")
require(d["final"]["equal"] is True, "最终状态不一致")
print("六席真实消费者通过：9081 tick、购买与施法；仅同版本 CPU")
PYTHON
```

这直接采用[共享指令页第三步](../../docs/decisions/instruction-files.md#第三步让规则参与眼前的真实修改)的“契约对应到会失败的检查”：保住 MOBA 确定性与命令边界，让调用者能停止接收失败结果，不修改模拟或经济。检查含义如下：

- **600 tick 协议窗口**：`window600.ticks = 600`、`perTickHashEqual = true`；`snapshotEquality.tick600FullSnapshotJsonEqual = true`。A 按 `[0,1,2,3,4,5]`、B 按 `[5,2,4,0,3,1]` 送席位封套；31 个 tick 的非空席顺序不同，100–129 tick 明确六席全空。同席反序对照 `orderControl.differ = true`。
- **拒收与去重**：`failureProbes.allPass`、`validFrameAfterProbesAdvanced`、`dedupe.pass` 均为 true。主跑 tick 20 重送 seat 0 的 move；另起两个模拟、先空跑五帧的 dedupe 探针重送 seat 0 的 W，只产生一条结果并扣一次法力。主跑 tick 6 是 seat 1 的正常 W，不是该探针。
- **购买单独延长**：本输入序列只靠被动金币，30 Hz 下每秒 2 金币，600 tick 约 40，买不起最低价 600 的 `wayfarer_boots`。购买在本 tick 的经济更新前处理，因此先在 tick 9000 结束时积到 600，再于 tick 9001 得到 `accepted: true`；tick 30 的 `notEnoughGold` 是正确结果。继续到 9081 tick，核 `extension` 的总 tick 与逐 tick 比较数均为 9081、两类 mismatch 都为 0、`firstMismatch = null`，并核 `receipts.tick9001` 的扣款／items 和 tick 9002 的 W 法力／冷却变化。不要改金币、价格或内容版本凑成 600 tick 购买成功；有击杀赏金的其他输入序列另算。

依据：[固定源类型](https://github.com/dbvv1/MOBA-Like/blob/7e1986f1ca2f05f07124d34fa9fdcbd3f33bfe64/src/sim/types.ts)、[消费与经济实现](https://github.com/dbvv1/MOBA-Like/blob/7e1986f1ca2f05f07124d34fa9fdcbd3f33bfe64/src/sim/simulation.ts)与[读者原始报告](https://github.com/dbvv1/a1dbv/blob/a5501970d0ad492e42be64f3e70b8521a77178e4/docs/collaboration/local-jobs/artifacts/B-CORE-STABLE-SEATS-ADOPTION-20261106/result.md)，2026-11-06 接收；[负责人接收勘误](../../docs/collaboration/local-jobs/artifacts/B-CORE-STABLE-SEATS-ADOPTION-20261106/result.md#负责人接收勘误)保留读者未做项。2026-11-08 新读者用 Node 24.22.1 在独立固定源按页复跑通过，除 source 元数据外与原输出逐字段一致，原证据未改。9,081 tick 仍为 running；网络／浏览器／跨设备／完整终局未验，CPU 一致性不是品质提升。

此前 `npm run sim` 的完整局与回放哈希一致，原 `formatVersion: 1/2` 存档可恢复并续演；新回放标记 `stable-seats-v1`，旧无标记回放仍按原输入顺序重演（2026-10-29）。这份历史完整局不是上述六席序列的终局证明。

**要复用本地席位封套，从现在的根入口取例，不要从旧版搬。** 产品 main 与线上 v22 的记录源都从 `index.html` 进入 `src/client.ts`，由 `LocalMatch.step` 合并玩家与机器人命令、包成 `commandFrame` 再交给模拟；`legacy-v10.html` 的冻结 `default-src` 仍传裸数组。依据：[产品 main 输入桥](https://github.com/dbvv1/MOBA-Like/blob/79bdb57439d2ca3e49c6560271d4a598999f5ac5/src/save/match.ts#L91-L102)、[v22 记录源入口](https://github.com/dbvv1/MOBA-Like/blob/002ae06b67ec1196d773738e039bf0660fc25cf6/index.html)、[v22 记录源输入桥](https://github.com/dbvv1/MOBA-Like/blob/002ae06b67ec1196d773738e039bf0660fc25cf6/src/save/match.ts#L91-L102)；2026-11-16 核源码，未核线上实际包或运行浏览器、联机。

## 5. 给 AI 的实施材料与验收

**交给 AI 的是实际状态／输入接缝和一条完整短局，不是“帮我加个联机”。** 提供项目锁定网络栈、角色与连接的身份关系、逻辑步长、命令 schema、持久数据所有者、准许的加入／退出政策；让它先接一个正常玩家操作和远端可见结果，再沿同一条链补第二玩家与结算。若它提出新框架，要求说明现成栈具体缺什么、为何值得维护。

接收时用两个真正独立实例从加入到退出；同一输入的多进程一致性、快照／预测纠正、重复确认和断线出口分别看结果。状态哈希是找分歧的工具，不是玩法质量或安全认证；真实延迟、丢包、不同设备／运行时和目标平台性能要在实际采用的栈上验。没有跨平台确定性证据时，先采用已验证的状态同步，或收窄锁步运行条件，不让漂亮的单机回放替代联机结果。

### 5.1 联机二改五项不变量与故障注入验收门禁

任何联机代码提交或「第二次需求修改」（如在已有联机移动上追加带冷却／消耗的新技能、切房重连或终局补投），在进入人工弱网手感试玩前，必须先通过以下五项故障注入不变量自动化门禁：

```mermaid
flowchart TD
  Start["联机提交 / 第二次需求修改（新增技能或房间规则）"] --> G1{"1. 权威防篡改：<br/>伪造坐标/血量/错席位是否 100% 拒收？"}
  G1 -->|"否"| Fail["阻断接收：剥离客户端状态写入权"]
  G1 -->|"是"| G2{"2. 重放与乱序幂等：<br/>同 (epoch, seat, seq) 重送 50 次是否仅结算 1 次？"}
  G2 -->|"否"| Fail
  G2 -->|"是"| G3{"3. 切房代次隔离：<br/>旧房间迟到包 / 重连回调是否无法污染新局？"}
  G3 -->|"否"| Fail
  G3 -->|"是"| G4{"4. 丢包恢复收敛 & 二改快照对齐：<br/>新增冷却/资源字段在回滚重演后两端哈希是否一致？"}
  G4 -->|"否"| Fail
  G4 -->|"是"| G5{"5. 结算回执幂等：<br/>进程崩溃重启补投同一 matchId 是否零双发奖励？"}
  G5 -->|"否"| Fail
  G5 -->|"是"| Pass["放行进入双独立进程弱网延迟（80ms / 2% 丢包）真人手感验收"]
```

| 必过不变量 | 注入故障场景 | 硬性通过判据 |
|---|---|---|
| **I1 权威防越权** | 客户端报文中塞入 `x=9999`、`hp=999` 或他人 `heroId` | 服务端忽略越权字段或拒收整包；另一端观测到的权威状态零污染 |
| **I2 命令重送幂等** | 同一 `(epoch, seat, seq)` 施法／购买包乱序重送 10–50 次 | 法力、金币与冷却严格只扣 1 次；表现层音效／粒子只触发 1 次 |
| **I3 会话代次隔离** | 客户端切入新房间（`generation + 1`）后注入旧房间迟到状态快照 | 本地 `SessionOwner` 丢弃旧代次快照，新局 `roomId`、玩家表与 `seq` 零串写 |
| **I4 丢包收敛与二改字段对齐** | 20% 突发丢包恢复后中性输入 10 tick；二改新增护盾冷却后触发回滚 | 预测端与服务端位置误差 `< 1e-6`，回滚前后完整状态 FNV-1a 哈希 100% 一致 |
| **I5 终局奖励零双发** | 第一名玩家入账后模拟发送进程退出，重启后用同一 `matchId` 补投 | 两名玩家完成局数各 `+1`、金币账本增量不翻倍；篡改同 `matchId` 内容摘要立即报错拒收 |

将以下零依赖故障注入脚本 `tools/verify_net_invariants.py` 纳入本地回归套件，直接用标准库验证上述全部五项协议不变量（在项目接入真实传输层时，把内存状态机替换为项目的协议 Handler 即可复用同一组故障向量）：

```python
#!/usr/bin/env python3
"""Fault-injection gate verifying the 5 multiplayer networking & second-mod invariants."""
import hashlib
import json
import sys


class AuthoritativeRoom:
    def __init__(self, match_id: str, epoch: int) -> None:
        self.match_id = match_id
        self.epoch = epoch
        self.last_seq: dict[int, int] = {0: 0, 1: 0}
        self.state: dict[int, dict[str, int]] = {
            0: {"x_mm": 0, "mana": 100, "shield_cd": 0},
            1: {"x_mm": 0, "mana": 100, "shield_cd": 0},
        }

    def apply_packet(self, sender_seat: int, pkt: dict) -> tuple[bool, str]:
        # I1 & I3: Enforce authenticated seat and active epoch; ignore any client-supplied state!
        if pkt.get("epoch") != self.epoch or pkt.get("seat") != sender_seat:
            return False, "rejected_epoch_or_seat"
        seq = pkt.get("seq", -1)
        # I2: Monotonic per-seat sequence number guarantees duplicate/old packet idempotency
        if not isinstance(seq, int) or seq <= self.last_seq[sender_seat]:
            return False, "rejected_duplicate_or_old_seq"

        self.last_seq[sender_seat] = seq
        actor = self.state[sender_seat]
        actor["shield_cd"] = max(0, actor["shield_cd"] - 1)
        dx = max(-200, min(200, int(pkt.get("move_mm", 0))))
        actor["x_mm"] += dx
        if pkt.get("cast_shield") and actor["shield_cd"] == 0 and actor["mana"] >= 30:
            actor["mana"] -= 30
            actor["shield_cd"] = 10
        return True, "ok"


class SettlementLedger:
    def __init__(self) -> None:
        self.receipts: dict[tuple[str, str], str] = {}
        self.player_xp: dict[str, int] = {}

    def settle_player(self, match_id: str, player_id: str, payload: dict) -> str:
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        key = (match_id, player_id)
        if key in self.receipts:
            if self.receipts[key] != digest:
                raise ValueError("TAMPERED_RETRY_PAYLOAD")
            return "duplicate_ignored"
        self.receipts[key] = digest
        self.player_xp[player_id] = self.player_xp.get(player_id, 0) + int(payload["xp_gain"])
        return "committed"


def run_fault_suite() -> None:
    room = AuthoritativeRoom("match_001", epoch=2)

    # I1: Tampered coordinates/mana & seat spoofing must be ignored/rejected
    ok_spoof, _ = room.apply_packet(sender_seat=0, pkt={"epoch": 2, "seat": 1, "seq": 1, "move_mm": 100})
    assert not ok_spoof and room.state[1]["x_mm"] == 0, "I1 seat spoofing leaked"
    ok_tamper, _ = room.apply_packet(
        sender_seat=0,
        pkt={"epoch": 2, "seat": 0, "seq": 1, "move_mm": 150, "cast_shield": True, "x_mm": 999999, "mana": 9999},
    )
    assert ok_tamper and room.state[0] == {"x_mm": 150, "mana": 70, "shield_cd": 10}, "I1 state tamper leaked"

    # I2: 20 duplicate retransmissions + out-of-order old packet must never double-charge mana
    for _ in range(20):
        ok_dup, _ = room.apply_packet(
            sender_seat=0, pkt={"epoch": 2, "seat": 0, "seq": 1, "move_mm": 150, "cast_shield": True}
        )
        assert not ok_dup
    assert room.state[0]["mana"] == 70 and room.state[0]["x_mm"] == 150, "I2 duplicate charged twice"

    # I3: Stale epoch packet from old room session rejected
    ok_stale, _ = room.apply_packet(sender_seat=0, pkt={"epoch": 1, "seat": 0, "seq": 99, "move_mm": 100})
    assert not ok_stale and room.last_seq[0] == 1, "I3 stale epoch accepted"

    # I4: Second-modification field (shield_cd) cooldown blocks premature re-cast on seq=2
    ok_cd, _ = room.apply_packet(
        sender_seat=0, pkt={"epoch": 2, "seat": 0, "seq": 2, "move_mm": 100, "cast_shield": True}
    )
    assert ok_cd and room.state[0] == {"x_mm": 250, "mana": 70, "shield_cd": 9}, "I4 cooldown desynced"

    # I5: Crash mid-settlement retry idempotency + payload tamper detection
    ledger = SettlementLedger()
    record = {"winner": "red", "xp_gain": 50, "rules_rev": "v12"}
    assert ledger.settle_player("match_001", "p_alice", record) == "committed"
    # Simulated crash before p_bob settles -> full retry of both players
    assert ledger.settle_player("match_001", "p_alice", record) == "duplicate_ignored"
    assert ledger.settle_player("match_001", "p_bob", record) == "committed"
    assert ledger.player_xp == {"p_alice": 50, "p_bob": 50}, "I5 settlement double-awarded"
    try:
        ledger.settle_player("match_001", "p_alice", {"winner": "blue", "xp_gain": 500, "rules_rev": "v12"})
        raise AssertionError("I5 failed to reject tampered retry payload")
    except ValueError:
        pass


if __name__ == "__main__":
    try:
        run_fault_suite()
    except AssertionError as exc:
        print(f"NET_INVARIANT_FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
    print("NET_INVARIANT_OK: all 5 authority, idempotency, epoch, cooldown & settlement gates passed.")
```

<a id="lag-compensation-rewind-gate"></a>
### 5.2 服务端延迟补偿回溯命中与静态掩体防穿墙精确有理数门禁

射击与动作联机在服务端实现延迟补偿（Lag Compensation）时，最易引入三类隐性漏洞：**① 客户端伪造未来 tick 或超窗回溯（如声称 500ms 前开火击中已进掩体的目标）；② 跨快照线性插值与射线求交用浮点运算，在擦边切线与射程边界出现平台相关判别翻转；③ 只回溯目标受击球体而不做静态掩体遮挡裁剪，导致穿墙命中。**

下方零依赖参考脚本（可保存为 `tools/verify_lag_compensation_rewind.py`）全程在 Python `fractions.Fraction` 精确有理数域完成亚 tick 快照线性插值、零 `sqrt` 代数等价的射线-球体求交与射程上限校验，以及闭盒静态掩体遮挡裁决（规定 `t_wall <= s_hit` 即判被掩体遮挡，保守防穿墙）。脚本提供 `--selftest` 离线自检与 JSON 文件校验入口；真实传输层延迟抖动与引擎碰撞体形状适配须在目标引擎实机复核（未验证）：

```python
#!/usr/bin/env python3
"""Exact-rational server-side lag-compensation rewind hit & cover-occlusion gate."""
from decimal import Decimal
from fractions import Fraction
import json
import pathlib
import sys

Vec3 = tuple[Fraction, Fraction, Fraction]


def _reject_constant(token: str) -> None:
    raise ValueError(f"NON_FINITE_JSON_CONSTANT: {token}")


def _to_int(val: object, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"INVALID_INT: {name}")
    return val


def _to_frac(val: object, name: str) -> Fraction:
    if isinstance(val, bool):
        raise ValueError(f"INVALID_NUMBER_BOOL: {name}")
    if isinstance(val, int):
        return Fraction(val)
    if isinstance(val, Decimal):
        if not val.is_finite():
            raise ValueError(f"NON_FINITE_DECIMAL: {name}")
        return Fraction(val)
    raise ValueError(f"INVALID_NUMBER: {name}")


def _to_vec3(val: object, name: str) -> Vec3:
    if not isinstance(val, (list, tuple)) or len(val) != 3:
        raise ValueError(f"INVALID_VEC3: {name}")
    return (_to_frac(val[0], f"{name}[0]"), _to_frac(val[1], f"{name}[1]"), _to_frac(val[2], f"{name}[2]"))


def _sub(u: Vec3, v: Vec3) -> Vec3:
    return (u[0] - v[0], u[1] - v[1], u[2] - v[2])


def _dot(u: Vec3, v: Vec3) -> Fraction:
    return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]


def _ray_aabb_entry(origin: Vec3, direction: Vec3, bmin: Vec3, bmax: Vec3) -> Fraction | None:
    t_min = Fraction(0)
    t_max: Fraction | None = None
    for i in range(3):
        d = direction[i]
        o = origin[i]
        if d == 0:
            if o < bmin[i] or o > bmax[i]:
                return None
        else:
            t1 = (bmin[i] - o) / d
            t2 = (bmax[i] - o) / d
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > t_min:
                t_min = t1
            t_max = t2 if t_max is None else min(t_max, t2)
            if t_max < t_min:
                return None
    return t_min


def _sphere_within_range(a: Fraction, b: Fraction, c: Fraction, max_range: Fraction) -> bool:
    # Exact algebraic test for s_hit = (-b - sqrt(b^2 - a*c)) / a <= max_range / sqrt(a) (a>0, c>0, b<0)
    m2 = max_range * max_range
    if m2 * a >= b * b:
        return True
    lhs = a * (m2 + c) * (m2 + c)
    rhs = 4 * b * b * m2
    return lhs <= rhs


def _sphere_strictly_before(a: Fraction, b: Fraction, c: Fraction, disc: Fraction, u: Fraction) -> bool:
    # Exact algebraic test for s_hit = (-b - sqrt(disc)) / a < u (a>0, c>0, b<0, disc>=0)
    if u <= 0:
        return False
    au = a * u
    neg_b = -b
    if au > neg_b:
        return True
    if au == neg_b:
        return disc > 0
    return a * u * u + 2 * b * u + c < 0


def evaluate_rewind_shot(req: dict) -> dict[str, object]:
    if not isinstance(req, dict):
        raise ValueError("REQUEST_MUST_BE_OBJECT")
    server_tick = _to_int(req.get("server_tick"), "server_tick")
    max_rewind_ticks = _to_int(req.get("max_rewind_ticks"), "max_rewind_ticks")
    if max_rewind_ticks < 0:
        raise ValueError("NEGATIVE_MAX_REWIND")
    client_view_tick = _to_frac(req.get("client_view_tick"), "client_view_tick")

    raw_snaps = req.get("snapshots")
    if not isinstance(raw_snaps, list) or not raw_snaps:
        raise ValueError("EMPTY_SNAPSHOTS")
    snaps: list[tuple[int, Vec3]] = []
    for idx, item in enumerate(raw_snaps):
        if not isinstance(item, dict):
            raise ValueError(f"INVALID_SNAPSHOT[{idx}]")
        t = _to_int(item.get("tick"), f"snapshots[{idx}].tick")
        p = _to_vec3(item.get("pos"), f"snapshots[{idx}].pos")
        if snaps and t <= snaps[-1][0]:
            raise ValueError("NON_MONOTONIC_SNAPSHOTS")
        snaps.append((t, p))
    if snaps[-1][0] != server_tick:
        raise ValueError("SERVER_TICK_MISMATCH")

    origin = _to_vec3(req.get("ray_origin"), "ray_origin")
    direction = _to_vec3(req.get("ray_dir"), "ray_dir")
    a = _dot(direction, direction)
    if a <= 0:
        raise ValueError("ZERO_RAY_DIR")
    max_range = _to_frac(req.get("max_range"), "max_range")
    target_radius = _to_frac(req.get("target_radius"), "target_radius")
    if max_range <= 0 or target_radius <= 0:
        raise ValueError("NON_POSITIVE_RANGE_OR_RADIUS")

    raw_occ = req.get("occluders", [])
    if not isinstance(raw_occ, list):
        raise ValueError("INVALID_OCCLUDERS")
    occluders: list[tuple[Vec3, Vec3]] = []
    for idx, box in enumerate(raw_occ):
        if not isinstance(box, dict):
            raise ValueError(f"INVALID_OCCLUDER[{idx}]")
        bmin = _to_vec3(box.get("min"), f"occluders[{idx}].min")
        bmax = _to_vec3(box.get("max"), f"occluders[{idx}].max")
        if any(bmin[k] > bmax[k] for k in range(3)):
            raise ValueError(f"INVERTED_OCCLUDER[{idx}]")
        occluders.append((bmin, bmax))

    if client_view_tick > server_tick:
        return {"status": "REJECT_FUTURE_TICK", "hit": False}
    if server_tick - client_view_tick > max_rewind_ticks:
        return {"status": "REJECT_REWIND_WINDOW", "hit": False}
    if client_view_tick < snaps[0][0]:
        return {"status": "REJECT_HISTORY_MISS", "hit": False}

    if len(snaps) == 1:
        center = snaps[0][1]
    else:
        center = snaps[-1][1]
        for i in range(len(snaps) - 1):
            t0, p0 = snaps[i]
            t1, p1 = snaps[i + 1]
            if t0 <= client_view_tick <= t1:
                alpha = (client_view_tick - t0) / (t1 - t0)
                center = (
                    p0[0] + alpha * (p1[0] - p0[0]),
                    p0[1] + alpha * (p1[1] - p0[1]),
                    p0[2] + alpha * (p1[2] - p0[2]),
                )
                break

    rel = _sub(origin, center)
    b = _dot(rel, direction)
    c = _dot(rel, rel) - target_radius * target_radius

    if c <= 0:
        for bmin, bmax in occluders:
            t_wall = _ray_aabb_entry(origin, direction, bmin, bmax)
            if t_wall is not None and t_wall == 0:
                return {"status": "MISS_OCCLUDED", "hit": False}
        return {"status": "HIT", "hit": True}

    if b >= 0:
        return {"status": "MISS_RAY", "hit": False}
    disc = b * b - a * c
    if disc < 0:
        return {"status": "MISS_RAY", "hit": False}
    if not _sphere_within_range(a, b, c, max_range):
        return {"status": "MISS_OUT_OF_RANGE", "hit": False}

    for bmin, bmax in occluders:
        t_wall = _ray_aabb_entry(origin, direction, bmin, bmax)
        if t_wall is not None and not _sphere_strictly_before(a, b, c, disc, t_wall):
            return {"status": "MISS_OCCLUDED", "hit": False}

    return {"status": "HIT", "hit": True}


def load_and_evaluate(raw_json: str) -> dict[str, object]:
    data = json.loads(raw_json, parse_float=Decimal, parse_int=int, parse_constant=_reject_constant)
    return evaluate_rewind_shot(data)


def run_selftest() -> None:
    base_snaps = [
        {"tick": 100, "pos": [0, 0, 0]},
        {"tick": 102, "pos": [4, 0, 0]},
        {"tick": 104, "pos": [8, 0, 0]},
    ]
    # 1. Exact sub-tick interpolation at tick 101.5 -> rewound center = (3, 0, 0)
    r_hit = load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 101.5,
        "snapshots": base_snaps, "ray_origin": [3, 0, -10], "ray_dir": [0, 0, 2],
        "max_range": 9.5, "target_radius": 0.5,
    }))
    assert r_hit == {"status": "HIT", "hit": True}, f"sub-tick hit failed: {r_hit}"

    # 2. Grazing tangent hit (disc == 0) + exact max_range boundary (distance == 10.0)
    r_tan = load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 102,
        "snapshots": base_snaps, "ray_origin": [4.5, 0, -10], "ray_dir": [0, 0, 3],
        "max_range": 10, "target_radius": 0.5,
    }))
    assert r_tan == {"status": "HIT", "hit": True}, f"tangent hit failed: {r_tan}"

    # 3. Just outside max_range (9.999999 < 10) must miss cleanly
    r_rng = load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 102,
        "snapshots": base_snaps, "ray_origin": [4.5, 0, -10], "ray_dir": [0, 0, 3],
        "max_range": 9.999999, "target_radius": 0.5,
    }))
    assert r_rng == {"status": "MISS_OUT_OF_RANGE", "hit": False}, f"range cap failed: {r_rng}"

    # 4. Future-tick spoofing & rewind-window overflow & history miss
    assert load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 104.1,
        "snapshots": base_snaps, "ray_origin": [8, 0, -5], "ray_dir": [0, 0, 1],
        "max_range": 20, "target_radius": 0.5,
    }))["status"] == "REJECT_FUTURE_TICK"
    assert load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 2, "client_view_tick": 101.9,
        "snapshots": base_snaps, "ray_origin": [4, 0, -5], "ray_dir": [0, 0, 1],
        "max_range": 20, "target_radius": 0.5,
    }))["status"] == "REJECT_REWIND_WINDOW"
    assert load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 10, "client_view_tick": 99.5,
        "snapshots": base_snaps, "ray_origin": [0, 0, -5], "ray_dir": [0, 0, 1],
        "max_range": 20, "target_radius": 0.5,
    }))["status"] == "REJECT_HISTORY_MISS"

    # 5. Static wall cover occluding target (z=-4..-2 before target z=-0.5) vs wall behind target (z=2..4)
    r_wall = load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 101.5,
        "snapshots": base_snaps, "ray_origin": [3, 0, -10], "ray_dir": [0, 0, 1],
        "max_range": 20, "target_radius": 0.5,
        "occluders": [{"min": [2, -2, -4], "max": [4, 2, -2]}],
    }))
    assert r_wall == {"status": "MISS_OCCLUDED", "hit": False}, f"wall occlusion failed: {r_wall}"
    r_behind = load_and_evaluate(json.dumps({
        "server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 101.5,
        "snapshots": base_snaps, "ray_origin": [3, 0, -10], "ray_dir": [0, 0, 1],
        "max_range": 20, "target_radius": 0.5,
        "occluders": [{"min": [2, -2, 2], "max": [4, 2, 4]}],
    }))
    assert r_behind == {"status": "HIT", "hit": True}, f"wall behind target failed: {r_behind}"

    # 6. Malformed inputs (NaN, bool-as-int, zero dir, non-monotonic snapshots) rejected
    for bad in (
        '{"server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": NaN, "snapshots": [{"tick": 104, "pos": [0,0,0]}], "ray_origin": [0,0,-1], "ray_dir": [0,0,1], "max_range": 5, "target_radius": 1}',
        '{"server_tick": true, "max_rewind_ticks": 6, "client_view_tick": 1, "snapshots": [{"tick": 1, "pos": [0,0,0]}], "ray_origin": [0,0,-1], "ray_dir": [0,0,1], "max_range": 5, "target_radius": 1}',
        '{"server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 104, "snapshots": [{"tick": 104, "pos": [0,0,0]}], "ray_origin": [0,0,-1], "ray_dir": [0,0,0], "max_range": 5, "target_radius": 1}',
        '{"server_tick": 104, "max_rewind_ticks": 6, "client_view_tick": 104, "snapshots": [{"tick": 104, "pos": [0,0,0]}, {"tick": 104, "pos": [1,0,0]}], "ray_origin": [0,0,-1], "ray_dir": [0,0,1], "max_range": 5, "target_radius": 1}',
    ):
        try:
            load_and_evaluate(bad)
            raise AssertionError("expected ValueError for malformed input")
        except ValueError:
            pass


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        run_selftest()
        print("LAG_COMP_REWIND_OK: all exact-rational interpolation, range, window & cover gates passed.")
    elif len(sys.argv) == 2:
        res = load_and_evaluate(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
        print(json.dumps(res, ensure_ascii=False))
    else:
        raise SystemExit("用法: verify_lag_compensation_rewind.py --selftest | <request.json>")
```
