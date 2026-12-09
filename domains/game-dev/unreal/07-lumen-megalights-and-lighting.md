# 场景渲染与光照：Lumen 60fps 路径、MegaLights 正式版与两档设备验收

**✅ 以实际游戏相机和两档目标硬件（主力桌面／主机 60 fps 档 vs 掌机／入门 PC 60 fps 降级档）为标尺：调光期先锁死 `APostProcessVolume` 手动曝光基准（`AEM_Manual`）与角色剪影可读性，再用 UE 5.8 `Lumen`（含新增 `Lumen Lite` 辐照度场路径）打通室外—室内明暗过渡；多投影局部光源场景按硬件光追门槛启用 UE 5.8 正式转正（Production Ready）的 `MegaLights`，最后跑通固定机位截图＋CSV GPU Pass 耗时回归与 PSO 预热验收。** 不要在自动曝光大幅浮动时盲调灯强，不要靠叠满 Bloom 和拉高环境雾掩盖错误光比，也不要拿编辑器未限帧视口当发布性能证据。Unity URP／APV 对照见 [Unity 场景渲染与光照](../unity/07-scene-rendering-and-lighting.md)，材质参数制作沿[材质与特效](../assets/materials.md)。

本页基于 Epic 官方 UE 5.8 发布说明、Lumen Performance Guide 与 MegaLights 5.8 官方技术文档整理；容器内无 GPU 编辑器环境，具体帧耗时与时域降噪伪影须在目标显卡独立打包构建下用 `Unreal Insights`、`CsvProfile` 与 `stat gpu` 实测。

## 1. UE 5.8 照明路线与 MegaLights Production Ready 启用边界

Epic 明确 **UE 5.8 是转向 UE6 前最后一个计划内 UE5 大版本**，渲染重心全面转向“把全动态光照压进 60 fps 预算并消除编译/流式卡顿”（同步废弃旧 SSGI）：Lumen 在 Medium 档推出提速约 2 倍的 **`Lumen Lite`（Irradiance Field Gather）**，而 **`MegaLights` 在 UE 5.8 正式进入 Production Ready**（新增非半影区单光线跳过、基于光强衰减的早期剔除提速约 20%、次表面透射 SSS、共享 Froxel 的半透明与体积雾受光、前层高质量半透明照明、IES、Lighting Channels、云影与第一人称武器视模支持）。

**但 Production Ready 不等于“无条件全平台全开”——接入 `MegaLights` 前必须逐条核对以下硬边界、采样预算与不适用盲区：**

| 评估维度 | UE 5.8 `MegaLights` 工程边界与采样预算机制 | 盲区、禁用场景与回退动作 |
|---|---|---|
| **硬件与渲染管线门槛** | **必须开启 `Support Hardware Ray Tracing`**，依赖硬件光追、Shader Model 6 与 Wave Operations（PS5、Xbox Series X\|S、支持 HWRT 的桌面 GPU），且**仅支持 Deferred Renderer** | **不兼容 Forward Renderer、移动端、Switch / Switch 2 与上世代主机**；完全不用的项目设 `r.MegaLights.Supported=0` 剥离着色器编译开销，跨平台项目在掌机/核显 DeviceProfile 设 `r.MegaLights.Allowed=0` 自动回退 |
| **每像素固定采样预算** | 随机重要性采样直接光：按 `r.MegaLights.DownsampleMode` 与每降采样像素固定样本数 `r.MegaLights.NumSamplesPerPixel` 统一完成着色与阴影求值，GPU 成本近乎恒定 | 单像素受过多重叠强光影响或灯具嵌进墙体几何内部时，样本被遮挡灯瓜分，降噪器被迫涂抹并产生动态鬼影；须收紧 `AttenuationRadius`／聚光锥角并用 `r.MegaLights.Visualize.LightComplexity 1` 揪出偷样本的隐藏灯 |
| **阴影源选择（RT vs VSM）** | 默认先走短距离保守屏幕空间追踪（`r.MegaLights.ScreenTraces.Quality`）捕捉细微接触阴影，出屏幕后接 HWRT 简化 BVH，支持真实面光源软阴影且无逐灯额外深度开销 | **局部灯的 `MegaLights Shadow Method` 默认保持 `Ray Tracing`，切勿批量改成 `Virtual Shadow Map`**——否则每盏灯仍需逐帧光栅化准备 VSM 深度页，CPU、显存与 GPU 逐灯成本瞬间反弹；简化 BVH 阴影漏光时在静态网格单独调小 Nanite `Fallback Relative Error` |
| **主太阳光与特殊体积盲区** | 极适合承担夜景街区、机房、科幻走廊中数十至数百盏局部点光、聚光、纹理面光及稀疏 Niagara 粒子灯（`r.MegaLights.SimpleLightMode`） | **强平行主光（太阳）默认不进 MegaLights**（保持 `r.MegaLights.DirectionalLights=0`，继续走 Deferred + VSM，防远景 BVH 精度不足及室内像素被太阳抢采样）；**Single Layer Water、Volumetric Clouds 与 Heterogeneous Volumes 暂不支持**；避免大面积 Alpha Masked 铁丝网强开昂贵的 `r.MegaLights.HardwareRayTracing.EvaluateMaterialMode=1` |

**依据**：[UE 5.8 正式发布公告（2026-06-23）](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available)、[MegaLights 官方文档](https://dev.epicgames.com/documentation/unreal-engine/megalights-in-unreal-engine)、[Lumen Performance Guide（含 Lumen Lite）](https://dev.epicgames.com/documentation/unreal-engine/lumen-performance-guide-for-unreal-engine)、[UE 5.8 Release Notes](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-8-release-notes)；核实截至 2026-12-08。

## 2. 稳 60fps 的 Lumen／MegaLights 分档 CVar 对照表与 `DefaultScalability.ini`

UE 默认主机配置常以 30 fps（`Epic` 档，`1080p` 内部渲染经 TSR 上采样输出 `4K`，Lumen GI + 反射预算约 `8 ms`）起步；**要稳住 60 fps（将 Lumen 压进 `~4 ms` 预算），必须在 `DefaultScalability.ini` 与平台 `DeviceProfiles.ini` 对齐 `High`（次世代主机／主流独显 60 fps）与 `Medium`（UE 5.8 `Lumen Lite` 掌机／Switch 2／入门 PC 60 fps）关键 CVar**：

| CVar 键名 | `Epic`（30fps 高画质） | `High`（主机／PC **60fps 主力**） | `Medium`（5.8 **`Lumen Lite` 60fps**） | 性能与画面取舍机理 |
|---|---|---|---|---|
| `sg.GlobalIlluminationQuality` | `3` | `2` | `1` | 每降一档 Lumen GI 耗时约减半；Low（`0`）彻底关闭 Lumen 改用无阴影 Skylight |
| `r.Lumen.FinalGatherMethod` | `1`（Screen Probe） | `1`（Screen Probe） | **`0`（Irradiance Field Gather）** | UE 5.8 `Lumen Lite` 核心：世界空间辐照度探针带遮挡插值，比 High 档快约 **2 倍**且保留动态 GI 光比 |
| `sg.ReflectionQuality` | `3` | `2` | `1` | 控制反射光线预算与降采样策略 |
| `r.Lumen.Reflections.Allow` | `1` | `1` | **`0`（切 SSR + GI 粗糙高光）** | Medium 或 Series S 级设备置 `0` 改走 SSR + Lumen GI 粗糙镜面近似，直接省下 `1 ms+` |
| `r.Lumen.Reflections.MaxRoughnessToTraceForFoliage` | `0.2–0.4` | **`0.0`** | `0.0` | 植被与次表面材质极难察觉精确镜面反射，置 `0` 免除整片森林发射昂贵的专用反射射线 |
| `r.RayTracing.Culling` | `1–2` | **`3`（距离+立体角联合剔除）** | `3`（或回退全局距离场 SWRT） | 将 `Stat SceneRendering` 中 `Ray tracing active instances` 压在 `< 100,000`，控制每帧 TLAS 重建耗时 |
| `r.MegaLights.Allowed` | `1` | `1` | **`0`（非 HWRT / 带宽受限档关闭）** | 在支持 HWRT 的 High/Epic 档承担多投影局部灯，在掌机/入门档回退精选少量直接灯 |
| `r.MegaLights.FrontLayerTranslucency.SpecularOnly` | `0` | **`1`（前层半透明仅算高光）** | `1` | 大面积玻璃/烟雾开启完整前层半透明会使光照成本翻倍，置 `1` 让漫反射复用 Froxel 体积采样 |
| `r.Shadow.Virtual.Nanite.AllowTessellationLocal` | `1` | **`0`（局部灯禁阴影置换细分）** | `0` | UE 5.8 新增运行时开关：保留主太阳方向光细分，切断多局部灯下的 Nanite 置换阴影暴涨 |

```ini
; Config/DefaultScalability.ini —— 面向稳 60fps 的 High 主力档与 Medium (Lumen Lite) 工程覆写配方
[GlobalIlluminationQuality@2]
r.Lumen.FinalGatherMethod=1
r.Lumen.ScreenProbeGather.ScreenTraces.HZBTraversal.SkipUnlitHits=1 ; 5.8 新增：跳过微小 Unlit 自发光命中，抑制萤火虫噪点

[GlobalIlluminationQuality@1]
r.Lumen.FinalGatherMethod=0 ; UE 5.8 Lumen Lite 辐照度场采集，保住室内外动态漫反射同时提速约 2x

[ReflectionQuality@2]
r.Lumen.Reflections.Allow=1
r.Lumen.Reflections.MaxRoughnessToTraceClamp=0.35
r.Lumen.Reflections.MaxRoughnessToTraceForFoliage=0.0 ; 严禁树叶/草地发射独立反射光线

[ReflectionQuality@1]
r.Lumen.Reflections.Allow=0 ; Medium 档由 SSR + Lumen GI Rough Specular 无缝接管

[ShadowQuality@2]
r.MegaLights.Allowed=1
r.MegaLights.FrontLayerTranslucency.SpecularOnly=1
r.Shadow.Virtual.Nanite.AllowTessellationLocal=0

[ShadowQuality@1]
r.MegaLights.Allowed=0
r.Shadow.Virtual.Nanite.AllowTessellationDirectional=0
r.Shadow.Virtual.Nanite.AllowTessellationLocal=0
```

```ini
; Platforms/PS5/Config/PS5DeviceProfiles.ini —— 主机默认是 30fps (Epic)，目标 60fps 须在设备配置显式降为 High (2)
[PS5 DeviceProfile]
+CVars=sg.GlobalIlluminationQuality=2
+CVars=sg.ReflectionQuality=2
+CVars=r.RayTracing.Culling=3
+CVars=r.RayTracing.Culling.Radius=15000
+CVars=r.RayTracing.Culling.Angle=0.5
```

## 3. 防 AI 视觉回归误判铁律：先锁死手动曝光标尺，再逐层调光

**AI 改场景灯光最隐蔽的“假修复”与视觉误判，是在 `AEM_Histogram` 自动曝光开启且适应区间极宽（如 `[-4, +12]`）的状态下改灯并截图比对——即使 AI 把太阳光强砍掉 75% 或把室内间接光调崩，自动曝光也会在 2 秒后把画面重新拉回差不多的平均中灰，静态截图看似“光比正常”，玩家实机从亮处冲进门洞的前 1.5 秒却是一片死黑！**

```mermaid
flowchart LR
  Lock["1. 调光/回归期锁死 AEM_Manual + 固定 EV100 + 局部曝光对比度置 1.0"] --> Geo["2. 核外墙实体厚度（10-20cm 防漏光）与 PBR BaseColor 安全域（0.04-0.82）"]
  Geo --> Sun["3. 定主平行光（VSM）+ SkyAtmosphere / SkyLight 室外绝对照度"]
  Sun --> Indoor["4. 验门洞至暗室 Lumen 间接弹射 + 多投影灯开启 MegaLights（1P 视模用 Lighting Channels 独立护高光）"]
  Indoor --> Clamp["5. 终版玩法交付仅按需开窄区间自动曝光（Min/Max EV 差 <= 2.5 档）并拉高进门适应速度"]
  Clamp --> Gate["6. 独立构建跑固定机位 A/B 截图 + CsvProfile GPU Pass 耗时与 PSO 首帧零卡顿验收"]
```

在调光基准关卡或视觉回归测试模式中，通过专用标定 `APostProcessVolume`（或 C++ 测试入口）强制锁死手动曝光（`AEM_Manual`）与中性局部对比度，并用 Editor Python 一并巡检关卡局部灯衰减半径（防止 AI 摆出 `AttenuationRadius = 50000` 的巨型点光偷走全图 MegaLights 样本）：

```cpp
// LightingCalibrationHelper.cpp —— 视觉回归与调光基准期锁定物理手动曝光，杜绝自动曝光掩盖光比错误
#include "Engine/PostProcessVolume.h"

void LockPostProcessForLightingCalibration(APostProcessVolume* CalibrationPPV, float TargetFixedEV100) {
  if (!IsValid(CalibrationPPV)) return;
  FPostProcessSettings& PP = CalibrationPPV->Settings;

  // 1. 强制切为手动曝光（AEM_Manual），切断直方图动态浮动（注意必须同时置 bOverride_* 为 true！）
  PP.bOverride_AutoExposureMethod = true;
  PP.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;

  // 2. 剥离物理相机快门/光圈耦合，直接以 AutoExposureBias 锁定目标 EV100（如正午室外 13.5，昏暗机房 6.5）
  PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
  PP.AutoExposureApplyPhysicalCameraExposure = false;
  PP.bOverride_AutoExposureBias = true;
  PP.AutoExposureBias = TargetFixedEV100;

  // 3. 归零局部曝光（Local Exposure）对高光压暗与暗部提亮的自动粉饰，让薄墙漏光、死黑与过曝无处藏身
  PP.bOverride_LocalExposureHighlightContrastScale = true;
  PP.LocalExposureHighlightContrastScale = 1.0f;
  PP.bOverride_LocalExposureShadowContrastScale = true;
  PP.LocalExposureShadowContrastScale = 1.0f;
}
```

```python
# Scripts/audit_megalights_bounds.py —— 无头巡检关卡局部灯衰减半径与阴影模式，防巨型包围盒抢占 MegaLights 样本
import sys
import unreal

MAX_LOCAL_LIGHT_RADIUS_CM = 4500.0

def audit_level_lights(map_path: str) -> int:
  unreal.EditorLoadingAndSavingUtils.load_map(map_path)
  actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
  bad = 0
  for actor in actor_sub.get_all_level_actors():
    for comp in actor.get_components_by_class(unreal.LocalLightComponent):
      radius = comp.get_editor_property("attenuation_radius")
      if radius > MAX_LOCAL_LIGHT_RADIUS_CM:
        unreal.log_error(f"[MegaLights] {actor.get_actor_label()} 衰减半径 {radius}cm 超上限 {MAX_LOCAL_LIGHT_RADIUS_CM}cm，会跨墙偷走采样预算！")
        bad += 1
  return 1 if bad else 0

if __name__ == "__main__":
  sys.exit(audit_level_lights("/Game/Maps/Lvl_LightingBenchmark"))
```

**三条调光期硬约束：**
1. **墙厚与 PBR 反照率先行**：Lumen 依赖 Surface Cache 与网格距离场，用单面无厚度 Plane 拼房间必漏光（外墙与隔断至少给 `10–20 cm` 封闭实体厚度；误把运行时会移动的网格标成 `Static` 还会每帧打爆全局距离场静态缓存，可用 `r.GlobalDistanceField.Debug.LogModifiedPrimitives 1` 抓出违规 Actor）。
2. **第一人称武器暗室防死黑**：利用 UE 5.8 MegaLights 新增的 **First-Person Perspective Weapon Support** 与 **Lighting Channels** 为持枪视模提供克制的专属结构高光（同 [FPS 1P 补光契约](../../../docs/research/2026-11-27-aaa-fps-architecture-and-judge-teardown.md)），不靠把全场 Skylight 拉亮洗灰暗部。
3. **动态拉闸关灯四层同验**：关灯事件必须同步切换**直接光源强度、灯具材质 Emissive 参数（严禁留一块小面积超高自发光网格充当唯一照明，否则必出斑驳噪点）、Lumen 表面缓存刷新及 AI／玩法可见度状态**；若玩法在低配档彻底关闭了 GI，可通过 UE 5.8 新增的 `UGameUserSettings::IsGlobalIlluminationAllowed()` 切换对应的兜底补光 PostProcessVolume。

## 4. 固定机位截图 + CSV GPU Pass 耗时自动化回归门禁

**渲染回归严禁加 `-NullRHI`（空 RHI 不执行任何 GPU 光照着色）！** 在带目标显卡的验证机上，对基准关卡定死 3 个标准 `BugItGo` 机位（室外强逆光口、明暗交界门洞、多灯 MegaLights 机房），在锁定 `AEM_Manual` 且预留 3 秒让 TSR／Lumen Radiance Cache／MegaLights 时域累积收敛后，自动输出 `1080p` 截图与 `CsvProfile` 逐 Pass 耗时（注意：单测 Lumen 或 MegaLights 独立净成本时加 `r.RDG.AsyncCompute 0` 消除异步计算重叠干扰；测实机总帧耗时保持默认开启 Async Compute）：

```bash
# 在带真实 GPU 的验证机运行固定机位截图 + CSV GPU Pass 采样（严禁携带 -NullRHI！）
UnrealEditor-Cmd "<ProjectPath>/<Project>.uproject" \
  "/Game/Maps/Lvl_LightingBenchmark?game=/Script/MyGame.LightingBenchmarkGameMode" \
  -game -ResX=1920 -ResY=1080 -WinX=0 -WinY=0 -FixedSeed -NoVSync -Unattended -NOP4 \
  -csvGpuStats \
  -ExecCmds="r.PSOPrecaching 1; sg.GlobalIlluminationQuality 2; sg.ReflectionQuality 2; BugItGo 1250.0 -420.0 185.0 -8.0 90.0 0.0; CsvProfile Start; Delay 3.0; HighResShot 1920x1080 filename=Saved/VisualRegression/Shot_Corridor_High.png; CsvProfile Stop; Quit"
```

```python
# Scripts/check_gpu_csv_and_shot_regression.py —— 校验固定机位截图防黑屏 + CsvProfile GPU Pass P95 预算门禁
import csv
import glob
import os
import struct
import sys

# 面向目标 60fps（16.67ms 总帧预算）的关键 GPU 指标 P95 硬红线（单位：ms，按项目基准显卡标定）
BUDGETS_MS = {
    "FrameTime": 16.0,
    "GPU": 14.5,
    "GPU/LumenScreenProbeGather": 2.6,
    "GPU/LumenReflections": 1.8,
    "GPU/MegaLights": 2.8,
    "GPU/ShadowDepths": 1.6,
}

def verify_png_non_empty_and_header(png_path: str) -> bool:
  if not os.path.isfile(png_path) or os.path.getsize(png_path) < 16384:
    print(f"[FAIL] 截图文件缺失或体积异常过小（疑似黑屏/未收敛）: {png_path}", file=sys.stderr)
    return False
  with open(png_path, "rb") as fp:
    sig = fp.read(24)
  if sig[:8] != b"\x89PNG\r\n\x1a\n":
    print(f"[FAIL] 非合法 PNG 文件头: {png_path}", file=sys.stderr)
    return False
  width, height = struct.unpack(">II", sig[16:24])
  if (width, height) != (1920, 1080):
    print(f"[FAIL] 截图分辨率失配: 实际 {width}x{height}，期望 1920x1080", file=sys.stderr)
    return False
  print(f"[OK] 固定机位回归截图已生成且尺寸合规: {png_path} ({os.path.getsize(png_path) // 1024} KB)")
  return True

def check_latest_csv(csv_dir: str, shot_path: str) -> int:
  ok_shot = verify_png_non_empty_and_header(shot_path)
  files = sorted(glob.glob(os.path.join(csv_dir, "*.csv")), key=os.path.getmtime)
  if not files:
    print(f"[FAIL] 未在 {csv_dir} 找到 CsvProfile 输出文件！", file=sys.stderr)
    return 2
  with open(files[-1], "r", encoding="utf-8", errors="replace") as fp:
    rows = list(csv.DictReader(fp))
  steady_rows = rows[30:] if len(rows) > 40 else rows  # 跳过前 30 帧镜头瞬移与时域缓存预热期
  if not steady_rows:
    print("[FAIL] CSV 稳态采样帧数不足！", file=sys.stderr)
    return 2

  failed = not ok_shot
  for col, limit_ms in BUDGETS_MS.items():
    vals = sorted(float(r[col]) for r in steady_rows if col in r and r[col] not in ("", "nan"))
    if not vals:
      continue
    p95 = vals[min(int(len(vals) * 0.95), len(vals) - 1)]
    tag = "FAIL" if p95 > limit_ms else "OK"
    print(f"[{tag}] {col}: P95={p95:.2f} ms (budget <= {limit_ms:.2f} ms)")
    if p95 > limit_ms:
      failed = True
  return 1 if failed else 0

if __name__ == "__main__":
  csv_folder = sys.argv[1] if len(sys.argv) > 1 else "Saved/Profiling/CSV"
  png_file = sys.argv[2] if len(sys.argv) > 2 else "Saved/VisualRegression/Shot_Corridor_High.png"
  sys.exit(check_latest_csv(csv_folder, png_file))
```

| 交付验收门槛 | 实机与脚本核查动作 | 典型 AI 失败反例 |
|---|---|---|
| **曝光诚实且明暗交界可读** | 锁 `AEM_Manual` 比对改前改后同机位截图；再开终版曝光从正午室外冲进背光门洞瞄准暗角敌人 | 靠自动曝光掩盖光源量级填错 10 倍，或硬抬 Skylight 把暗部立体阴影全洗成发白灰雾 |
| **动态移动无严重降噪鬼影** | 开启 MegaLights／Lumen 后快速横移甩枪，配合 UE 5.8 `snapshothitches -start` 自动抓拍卡顿尖峰帧 | 只交静止截图报“画质完美”，实玩中铁丝网、1P 枪口或嵌墙面光周围拖出半米长噪点残影 |
| **Medium（Lumen Lite）不丢玩法信息** | 切 `sg.GlobalIlluminationQuality 1` + `sg.ReflectionQuality 1` 重跑同一暗室与 CSV 回归 | 低配档把关键警戒红灯、手电光束或危险地面投影一并裁没，导致玩家看不见陷阱 |
| **冷启动首战零着色器卡顿** | 清空本地 Shader/PSO 缓存后首次启动独立 `Development` 包并打出首枪爆炸光效 | 漏核 `r.PSOPrecaching=1` 与材质变体膨胀（可用 5.8 材质编辑器右下角实时 Shader 计数核查），首战卡顿 `150 ms+` |
