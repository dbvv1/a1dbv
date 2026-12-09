# 场景渲染与光照：Lumen 60fps 路径、MegaLights 正式版与两档设备验收

**✅ 以实际游戏相机和两档目标硬件（主力桌面／主机 60 fps 档 vs 掌机／核显降级档）为标尺：先锁主光方向、曝光基准与角色剪影可读性，再用 UE 5.8 轻量化 Lumen 动态全局光照打通室外—室内明暗过渡；多光源投影场景按需启用 UE 5.8 已正式进入 Production Ready 的 `MegaLights`，最后补齐 PSO 预编译与独立打包验收。** 不要靠叠满后处理 Bloom 和拉高环境雾掩盖错误的光比，也不要拿编辑器未限帧视口当发布性能证据。Unity URP／APV 对照见 [Unity 场景渲染与光照](../unity/07-scene-rendering-and-lighting.md)，材质参数制作沿[材质与特效](../assets/materials.md)。

本页基于 Epic 官方 UE 5.8 发布说明（Lumen 轻量化 60 fps 路径、MegaLights Production Ready、PSO Precaching 改进）整理；容器内无 GPU 编辑器环境，具体帧耗时与降噪伪影须在目标显卡打包构建下用 `Unreal Insights` 与 `stat gpu` 实测。

## 1. UE 5.8 照明路线怎么选：Lumen 轻量化与 MegaLights 正式版改变了什么

Epic 明确 **UE 5.8 是转向 UE6 前最后一个计划内 UE5 大版本**，渲染重心从加新概念转向“把动态光照压进 60 fps 预算并消除卡顿”：Lumen 新增面向 Switch 2 与主流 PC 的轻量化 60 fps 动态 GI 路径，而 **MegaLights 在 UE 5.8 正式进入 Production Ready 状态**（大幅降噪提速，补齐次表面透射 SSS、基于 Froxel 的半透明受光、IES 体积光、Lighting Channels、云影与第一人称视角支持）。

| 项目画面与设备定位 | UE 5.8 推荐照明组合 | 关键硬边界与防踩坑条件 |
|---|---|---|
| 主流 PC／主机 3D 动作、射击、探索（要求室内外无缝过渡与开关灯动态响应） | ✅ **Lumen GI & Reflections（优先测 5.8 60fps 档位）+ Virtual Shadow Maps（VSM）** | **启用 Lumen GI 后静态预计算 Lightmap 贡献默认停用**，不要一边开 Lumen 一边让 Agent 写烘焙脚本；网格须有合格 Lumen Card／距离场表达，过薄单面墙会漏光 |
| 夜景街区、工业机房、科幻走廊等需要数十盏带软阴影的局部面光／聚光／纹理灯 | 🧪 **UE 5.8 `MegaLights`（Production Ready）** | 以统一随机采样预算承担海量投影灯，避免传统 VSM 每加一盏投影点光就成倍爆显存与帧耗；**强依赖时域累积降噪，快速甩镜头、闪烁警报灯与高对比细栏杆处须在实机移动中专门查噪点拖影** |
| 固定关卡、极致高帧率竞技或必须兼容旧移动／超低功耗设备 | ✅ **静态／固定烘焙（GPU Lightmass）或 Forward Shading + 少量关键动态主光** | 保住主光剪影、落地阴影（或简化投影）与敌我辨识度；跨两套截然不同的 GI 管线维护两份灯光师工时极高，小团队先定死主战场档位 |

**依据**：[UE 5.8 正式发布公告（2026-06-23）](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available)、[UE 5.8 Release Notes（MegaLights Production Ready 清单）](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-8-release-notes)、[Lumen 技术文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine)；核实截至 2026-12-08。

## 2. 六步调光顺序：先锁曝光标尺，再逐层开灯

**AI 改场景灯光最常见的负优化，是在自动曝光（Auto Exposure）大范围浮动的情况下盲调光源强度与材质粗糙度——越调越灰、进门一片死黑、出门全屏过曝。** 调光期间必须先固定曝光基准，按单变量顺序推进：

```mermaid
flowchart LR
  Cam["1. 锁真实玩法机位 + PostProcess 固定曝光标尺"] --> Sun["2. 主方向光 + SkyAtmosphere / SkyLight 定室外大光比"]
  Sun --> GI["3. 校验门洞 / 室内纵深的 Lumen 间接漫反射（查薄墙漏光与地面黑电平）"]
  GI --> Local["4. 按动线补局部功能灯（多投影灯场景对比开启 MegaLights）"]
  Local --> Grade["5. 收窄自动曝光补偿区间 + 克制叠 Bloom / 局部雾"]
  Grade --> Ship["6. Development 独立打包：验 High / Medium 两档与 PSO 首帧零卡顿"]
```

1. **先把墙厚和材质 PBR 底线立住，再怪 Lumen 漏光或发灰**：Lumen 依赖表面缓存（Surface Cache）与网格距离场；用单面无厚度 Plane 拼房子必然漏光（外墙与隔断至少给 `10–20 cm` 实体厚度并拆成模块化闭合网格），材质 BaseColor 避开纯白 `1.0` 与纯黑 `0.0`，否则间接弹射要么过曝发粉、要么彻底死黑。
2. **多灯夜景直接对比 MegaLights，而不是手关全部局部灯阴影**：以前为了保帧率把走廊 20 盏灯的 `Cast Shadows` 全关掉，会导致灯光穿透隔墙照亮隔壁房间、空间层次全毁；在 UE 5.8 开启 MegaLights 后保留真实遮挡，并利用 5.8 新增的 **Lighting Channels** 与 **第一人称视角支持** 单独保护主角持枪视模的机械结构高光（防死黑原则同 [FPS 1P 补光契约](../../../docs/research/2026-11-27-aaa-fps-architecture-and-judge-teardown.md)）。
3. **动态关灯／破坏二改必须四层同验**：触发“拉闸断电”事件时，必须同时同步 **直接光源强度、灯具材质 Emissive 参数、Lumen 表面缓存刷新响应（避免巨型自发光网格充当唯一主光源导致噪点闪烁）、以及音频／玩法可见度标记**。

## 3. 两档画质降级与 PSO 卡顿命令行诊断

**不要只交一张静态高配截图。** 独立打包（`Development` 配置，关闭编辑器后台开销）后，在同一条“室外强光 → 昏暗门洞 → 多灯交火机房”路线上采集两档 Scalability 与首次开火／开门的帧时间分布：

```ini
; DefaultEngine.ini / 调试控制台常用核查项（仅作诊断切入入口，按目标硬件标定）
; 1. 核查 PSO 预编译与首次绘制尖峰（UE 5.8 已强化 PSO Precaching）
r.PSOPrecaching=1

; 2. 在实机控制台分层拉取 GPU Pass 耗时与 Lumen / VSM / MegaLights 统计
; stat unit
; stat gpu
; profilegpu
; UnrealEditor-Cmd 打包前也可通过 -trace=default,gpu 导出给 Unreal Insights 离线比对
```

| 交付验收门槛 | 实机核查动作 | 典型 AI 失败反例 |
|---|---|---|
| **明暗交界战斗可读** | 从正午室外冲进背光门洞并立即转身瞄准暗角敌人 | 自动曝光适应太慢导致进门前 2 秒全黑，或硬抬 Skylight 把暗部阴影全洗成灰雾 |
| **动态移动无严重鬼影** | 开启 MegaLights／Lumen 后快速横移甩枪、观察铁丝网／水面／1P 枪口边缘 | 只截静止画面报“画质极佳”，实玩时移动物体拖出半米长噪点残影 |
| **Medium 降级档不丢玩法信息** | 切 `sg.GlobalIlluminationQuality 1` / `sg.ShadowQuality 1` 重走同一暗室 | 低配档把关键警戒红灯、手电光束或危险地面投影一并裁没，导致关卡无法正常通关 |
| **冷启动首战不卡死** | 清空本地着色器缓存后首次进入打包版并触发第一发投射物／爆炸灯光 | 漏配材质与特效的 PSO 预热，首枪卡顿 `150 ms+` 却拿第二次重跑的稳态平均 FPS 交差 |
