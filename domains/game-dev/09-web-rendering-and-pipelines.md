# 09 Web 渲染方案与资产解耦

> 回答两个核心问题：**① 为什么网页 3D 游戏反复“越改越灰或沦为缝合怪”？② 3D 美术／动作／战斗特效如何与 Web 运行时解耦，并按画质目标选对 2026 Web 渲染管线？**

## 1. 30 秒结论：网页画质弱，先查资产断代、光照标定与评估门禁

**桌面 Web 运行时早已不是不能跑高面数的瓶底；画质长期原地打转甚至负优化，多数出在“2005 旧资产硬拼代码方块＋色调映射失调＋拿 FPS 当画质”。** 第 9 批《雪线回波》在桌面 RTX 5070 上用 WebGL2 跑出 `5,783,263` 三角面、`1,881` calls 与 `100.2 FPS`（[第 9 批负优化复盘](../../docs/collaboration/demo-trial-20261117.md#ninth-batch-snowline-aaa)），帧耗裕度充足，但同机位画面仍被真人判定显著劣于旧基线——根源是把高面数与开启 `N8AO`/`CSM`/`AgX` 等名词误当成画面提升，未阻断 **P5 暗部抬灰（`18.31 → 49.92`）、2005 低模与旧方块混排“缝合怪”、空手动捕硬套 IK** 等直观视觉退步。

## 2. 2026 主流高画质 Web 3D 渲染方案横评

**按原生照明／抗锯齿能力、3D 资产适配与生态成熟度选型，不为某个热门模型或单一示例换整栈。** 下表特性与包版本核自官方文档与 npm 发行源（2026-12-05 复核），切换管线前先跑同机位 1–2 镜 A/B 验证。

| 渲染方案 | 评级 | 关键渲染与画质能力 | 适合的 3D 游戏形态 | 采用条件与硬边界 |
|---|---|---|---|---|
| **Three.js `r187+` `WebGPURenderer` + TSL** | ✅ 采用（桌面高画质） | 原生 MRT 多目标、节点式 `SSGINode`（屏幕空间 GI）、`GTAONode`、`TRAANode`（速度缓冲时域抗锯齿）与 Bloom，自动输出 WGSL 并在不支持设备回退 WebGL2（[WebGPURenderer 手册](https://threejs.org/manual/pages/webgpurenderer)、[后处理文档](https://threejs.org/manual/pages/webgpu-postprocessing.html)、[r187 SSGI 示例](https://raw.githubusercontent.com/mrdoob/three.js/r187/examples/webgpu_postprocessing_ssgi.html)） | 现有 Three.js 写实或高质感 PBR 游戏平滑升级，需保留自定义材质/角色管线与可控包体 | **本仓第 10 批 RTX 5070 实测 100 FPS / 6/6 盲选胜出**（见 [§6 最小 A/B 实测](#webgpu-vs-webgl2-ab)）；默认附件预算下先用四个 RGBA16Float，格式和数量分开校验，需将旧 `EffectComposer` 重写为 TSL `RenderPipeline` |
| **Babylon.js `9.38.1`（`@babylonjs/core`，2026-12-01；9.0 起）** | 🧪 试用 | 8.0 起核心着色器原生双写 GLSL+WGSL（免去 >3 MB GLSL→WGSL 转译库）；9.0 **Frame Graph v1.0**（DAG 显存复用）、**Clustered Lighting**、带纹理发射的 **Area Lights**、WebGPU 计算着色器 **Volumetric Lighting**、Adobe 贡献 **Dynamic IBL Shadows** 及内置 Havok 物理与 Inspector（[9.0 官宣](https://blogs.windows.com/windowsdeveloper/2026/03/26/announcing-babylon-js-9-0)、[9.0 特性全览](https://babylonjs.medium.com/welcome-to-babylon-js-9-0-c3edc9ee6428)、[8.0 WGSL 说明](https://blogs.windows.com/windowsdeveloper/2025/03/27/announcing-babylon-js-8-0)） | 需要成套开箱即用引擎能力（体光、区域光、多盏动态灯光、Havok 物理、在线检查器）的中大型 3D 网页作品 | `IBL Shadows` 体素追踪目前**主要适用于静态投射体**，高频变形蒙皮角色实时重体素化开销高（[IBL Shadows 文档](https://aka.ms/babylon9IBLSDoc)） |
| **PlayCanvas `v2.24.3`（MIT，2026-11-23；v2.19+ 起）** | 🧪 试用 | WebGL2 + WebGPU 双后端、簇状照明，WebGPU 计算着色器 GPU 基数排序的 **3D Gaussian Splatting（3DGS）** 与分段流式加载 **Streamed SOG** LOD 管线（[PlayCanvas Engine](https://github.com/playcanvas/engine)、[v2.19 WebGPU+SOG 博文](https://github.com/playcanvas/blog/blob/main/blog/2026-06-03-new-in-supersplat-webgpu-and-streaming-bring-huge-performance-wins.md)、[GSplat 渲染器文档](https://developer.playcanvas.com/user-manual/gaussian-splatting/rendering-architecture/renderers)） | 实景扫描/重建背景＋低多边形碰撞代理网格＋前场少数高精度可动角色/载具的混合路线 | 3DGS 背景难做任意破坏或动态全局打光；云端编辑器强耦合其工作流，纯本地代码可控度弱于 Three/Babylon |
| **裸 WebGPU + WGSL（无引擎）** | 👀 评估 | 零外部框架包体、直接用 Compute Shader 在 GPU 现成生成海量实例植被/粒子与体积雾散射（如 [Abyssal Garden](https://github.com/Noniv/abyssal-garden) 97 KB 单 HTML 生成水下体积光与约两百万摇曳海藻） | **纯程序地貌、体积光雾、水下/流体物理等氛围展示与单主题原型** | 缺原生 glTF 蒙皮骨骼混合、物理碰撞与资产热替换；**不适合多角色持枪、UI 重度交互的写实战术游戏** |
| **WebGL2 定制 MRT 风格化／标定 PBR** | ✅ 采用 | 广兼容回退底座。风格化可走 MRT（Color + Depth + ObjectID + Normal）+ 仅背景 Kuwahara 笔触 + 选择性描边（如 [Blackout](https://github.com/anstapnever/blackout)）；写实 PBR 则配 2K HDRI、分级 CSM、半分辨率 AO 与**经校准的色调映射**（[世界光照与玩法提示](04-client-modules.md#世界光照与玩法提示后处理只改世界不把提示一起压暗)、[HDR＋N8AO＋CSM＋AgX 后处理栈](assets/materials.md#n8ao-csm-agx-stack)） | 全浏览器兼容发布、固定美术语法的风格化作品、或作为 WebGPU 不可用时的保底管线 | 原生缺乏动态漫反射 GI 与真体积散射；**不能盲目开启多层后处理**，每换一项色调映射或 AO 必须过同机位黑电平与对比度门禁 |

> 注：**Google Filament（WASM）** 适合将既有 C++ 高严密 PBR 管线移植到 Web，但其自身只是纯渲染器而非游戏引擎，且工具链贴近 C++/CMake，单人 Web 原型通常优先选前三者。

## 3. 拆解“Fable 5.2 类网页 3D 作品质感好”的四条真实机制与天花板

社区基于 `Claude Fable 5.2` 的高口碑网页 3D 作品（参考 [awesome-fable-5.2](https://github.com/fengyiqicoder/awesome-fable-5.2) 与 [03 节公开源码参照](03-generative-ai-in-games.md)），视觉出彩**不是单凭纯代码就自动做出 3A 写实人物**，而是沿四条结构路径分流：

1. **路线 A：概念图 ＋ Tripo 3D ＋ Three.js 多轮精修（带人物的头部作品真实做法）**：例如 *What the Water Keeps*（[TheNewStack 拆解](https://thenewstack.io/claude-fable-game-demos)）由作者用 Tripo 生成 3D 模型、Suno 配乐，再用 Three.js 自定义水面/灯笼光影组合；*Gilt & Gutter* 同样用 Tripo 出角色再绑定动画；国人长篇演示《雾锁山门 / Mist-Locked Mountain Gate》则是即梦出概念图＋Tripo 3D 模型＋Fable 多轮精修（并非纯手搓写实角色）。
2. **路线 B：放弃硬拼写实 PBR，用定制多通道（MRT）Shader 统一强艺术风格**：如 [Blackout](https://github.com/anstapnever/blackout) 用 Three.js r170 WebGL2 跑 6 步 MRT 链（硬边阴影 → Color/Depth/ObjectID/MaterialID/Normal → **仅背景施加 Kuwahara 水粉笔触** → 选择性描边 → 夜景胶片调色），并配合 `three-mesh-bvh` 穿模检测（`qa.mjs`）、`smooth.mjs` 与 `pops.mjs` 自动排障；同类还有世界空间笔触渲染的 *Oil Paint* 与全着色器彩铅 RPG *Brushwild*。
3. **路线 C：靠强氛围题材避开写实人形短板，配裸 WebGPU 或自写 WebGL2**：*Saltline*（[HuggingFace 拆解](https://huggingface.co/blog/aiddroid/how-saltline-ai-game-was-built-with-claude-fable)，约 `8 h / $550`）全靠雨夜集装箱港＋湿路高光粗糙度 Shader 出质感，刻意使用纯第一人称且敌人全为无人机与机器狗，规避了第三人称写实人体；[Abyssal Garden](https://github.com/Noniv/abyssal-garden)（`97 KB` 裸 WebGPU + WGSL）专注水下体积散射与两百万海藻实例化，且在 `prompt.txt` 强制规定**上下文隔离视觉 Critic（新子代理只看 6 张 1440p 固定机位图＋飞越录像、严禁看代码，按 Major/Medium/Minor 打回清零）**。
4. **硬边界反例**：用同样“裸 WebGPU ＋ 6 机位隔离 Critic”去纯代码造大众熟知的真实车辆（[Reddit 实录](https://reddit.com/r/ClaudeAI/s/fHqt8s59wU)），跑满 `7 小时 12 分钟`、8 轮、`~$348`，第 8 轮仍剩 **4 项 Major 形体缺陷**。说明写实人/枪/车近景无法绕开现代 3D 资产供给（见第 10 批实验 B 实证）。

## 4. 架构原则：3D 美术／动作资产与 Web 运行时彻底解耦

**先把可复用的资产与动作源从运行时分出来。** `glTF 2.0` 可作为角色、武器、第一人称手臂与模块建筑的交付合同；换引擎仍要复核材质、蒙皮、持枪姿态与镜头。渲染栈能改变边缘和受光，但本例没有靠换栈解决人物近景：

```mermaid
flowchart LR
  A["1. 上游现代资产与动作生产<br/>现代 PBR 角色/枪械/模块建筑<br/>(生成式 3D+Blender 重拓 / 合规扫描库)<br/>＋ 专用持枪战术动捕"] --> B["2. 引擎无关交付合同<br/>glTF 2.0 GLB (米制 Y-up)<br/>EXT_meshopt_compression + 量化<br/>KTX2 (BasisU) 纹理＋材质复用"]
  B --> C["3. 可替换 Web 渲染底座<br/>Three WebGPU/TSL<br/>或 Babylon 9 / PlayCanvas"]
  C --> D["4. 四道视觉反负优化门禁<br/>锁同机位 → 像素预筛 →<br/>双序盲评 → 非补偿否决"]
```

- **传输与显存规范**：面向 Web 传输和真机帧稳态，静态与骨骼动画网格优先 **`EXT_meshopt_compression` ＋ `KHR_mesh_quantization`**（解码器仅 ~32 KB，WASM SIMD 约 `1 GB/s` 级解码且同时压缩骨骼动画/变形目标；`Draco` 解码显著偏慢，仅保留给纯静态扫描件），贴图压成 **`KTX2`** 减显存（[glTF 资产规范](assets/3d.md#engine-agnostic-glb-contract)）。
- **禁止“半吊子换件”**：当主场景 80% 仍为程序方块壳时，切忌只塞入少量写实岩石和老旧人形；要么成组替换同风格现代套件（主角＋枪＋1P 手臂＋持枪动捕＋站房立面＋地形一次到位），要么先用同风格中景重塑打底。

<a id="tone-mapping-calibration"></a>

## 5. 色调映射、第 9 批“雪线缝合怪”机理与离线像素门禁

**色调映射只决定高光滚落与色域映射规则，绝不能“直接换上 `AgX` 就以为更电影感”。** 第 9 批《雪线回波》之所以在 `5,783,263` 三角面、`100.2 FPS`、零报错、自动通关全绿的前提下被真人一眼判负，根源是两层物理退步同时叠加却未被工程指标捕获：

1. **资产年代与粗糙度响应断层（“缝合怪”成因）**：场景主体 80% 仍为平坦 `BoxGeometry`，却混入 2005 年代低模 `Rocketbox Military_Male_01`、Blender 硬粘的无贴图灰方块护肩／枪件、被放大到 `1.6 m` 的塑料质感探照灯，以及高精 Poly Haven 扫描岩壁；空手平民步态动捕强套双骨手腕 IK 后左肘外撇、枪身陷胸。高精局部件非但没有拉高总分，反而把相邻程序方块的廉价感衬托得更刺眼。
2. **线性空间环境底光越界碰上 `AgX` 宽趾部曲线（P5 抬灰机理）**：`AgXToneMapping` 为保护高光不死白，压缩了中高频对比度斜率并放宽了暗部趾部（Toe）。当场景同时开启高 `HemisphereLight`、高 `environmentIntensity` IBL 与柔化暗隙的 `N8AO halfRes` 时，线性暗部辐照度被垫高至非零常数底，经 `AgX` 与 sRGB OETF 映射后，同机位阴影黑电平 `P5` 从 **`18.31` 暴涨至 `49.92`**（`+31.61`），深暗像素（`Y < 40`）占比从 **`19.85%` 坍塌到 `2.62%`**，`RMS` 亮度对比度跌去 **`32.33%`**（`50.7 → 34.31`），平均饱和度腰斩 **`45.01%`**（`0.2984 → 0.1641`），整幅冷暖光影退化为灰白雾纱。

| 色调映射路线（Three.js `r186+` 精确常量） | 适用场景 | 典型误用与防发灰校准规则 |
|---|---|---|
| **`THREE.ACESFilmicToneMapping`**（`4`） | **3A 户外／战术／竞速默认基线**：强明暗反差、冷暖对撞强烈的日光赛道、工业中继站与夜景交战 | 配合太阳辐射峰 `Y_max ≈ 8..16` 与下半球锁黑（`P10 <= 0.05`）的真 `.hdr` IBL（如 `Star-Rush-Reborn` RTX 5070 实测 `peak_linear_y = 15.19..15.54`、下半球 `P10 <= 0.0032`，四机位 `P5 = 2..27 <= 28`、`P95 - P5 = 131..221`）；严禁为提亮暗景把环境底光硬抬到 `> 0.4` |
| **`THREE.NeutralToneMapping`**（`7`，即 Khronos PBR Neutral） | 需要精确还原贴图固有色、避免色相漂移与过饱和发灰的写实 PBR 资产审视（[Khronos 官方说明](https://www.khronos.org/news/press/khronos-pbr-neutral-tone-mapper-released-for-true-to-life-color-rendering-of-3d-products)） | **严禁幻觉写成不存在的 `THREE.PBRNeutralToneMapping`（实测值为 `undefined`，会静默回退无色调映射）**；强逆光／爆炸高光滚落较陡，需配选择性 `emissive` Bloom |
| **`THREE.AgXToneMapping`**（`6`） | 高亮度色彩保持自然不偏色的极宽动态 HDR 管线 | **严禁配合高强度 `HemisphereLight`＋高 `environmentIntensity`＋全屏后乘 AO 直接套用**，宽趾部曲线会把暗部阴影黑电平抬灰（第 9 批实测 `P5: 18.31 → 49.92`、`RMS: 50.7 → 34.31`） |

### Blender 成片好看，进入 Web 后为何黑白反差不一样？

**先锁场景线性光，再校准显示端；曝光数值接近、甚至色调映射同名，都不能当成一致。** Blender 的曝光用 EV，`+0.58` 对应倍率 `2**0.58 ≈ 1.495`；Three 0.186.1 的 ACES Filmic 在曲线前却乘 `toneMappingExposure / 0.6`，设 `1.49` 实为 `2.483` 倍。Three 的 AgX 也不是 Blender OCIO 的完全等价实现。实际 WebGL `EffectComposer` 先将普通场景材质画进线性目标而不做 tone mapping，最终 `OutputPass` 统一做映射和 sRGB OETF；若把 DCC 已显示映射的 PNG 当成这一步的线性 HDR 输入，比较失效。

| 同一线性灰阶输入 | Blender 4.3.2 原生 AgX，Look None，+0.58 EV | Three ACES，曝光 1.49 | Three ACES，同前置倍率，曝光 0.897 | Three AgX，同前置倍率，曝光 1.495 |
|---:|---:|---:|---:|---:|
| 0.02 | 42 | 31 | 18 | 50 |
| 0.18 | 140 | 157 | 119 | 146 |
| 0.50 | 186 | 216 | 191 | 191 |
| 3.00 | 235 | 250 | 246 | 241 |

表中是 **8 位显示 RGB 的灰阶码值**（非线性光强）：Blender 以浮点 `bpy.data.images.new(..., float_buffer=True)` 填充 RGB、关闭 dither，再用 `image.save_render(..., scene=scene)` 实际输出 PNG；Three 两种曲线按安装版本 GLSL 的矩阵、曝光、钳位和 sRGB 传递函数在 CPU 计算，未启动 WebGL。输入增益相等后，灰阶 0.18 的 ACES 仍偏暗、0.5 又偏亮，不能把乘 0.6 当成输出校准公式。

**定位顺序（✅ 采用）**：

1. 同一次真实 DCC 渲染保存原生显示 PNG 和 **32 位场景线性 EXR**。另改显示曝光重存 EXR，确认浮点数据不变；控制条件是同一几何、光材、机位，而非重渲两张样片。
2. 把该 EXR 的线性像素代入真实运行时安装版本的输出 shader；再比较真实消费者在 beauty、AO／grade／bloom 后及最终显示的各阶段。一份工业庭院固定机位离线实验（480×270、32 CPU spp）中，EXR 改显示曝光后逐浮点最大差为 0、原始 PNG 重存逐通道最大差为 0；只替换输出公式，8 位 sRGB 码值加权亮度 P5/P95 从 17.71/190.90 变为 7.64/219.53，51.05% 像素至少一通道偏差超过 10/255。阴影更黑、高光更硬可由显示端独立造成，不必先重做材质。机械匹配输入增益反而使平均绝对 RGB 码值误差从 12.40 增至 19.64；同倍率的 Three AgX 仍为 9.10。此为同一离线 beauty 的显示实验，不是 GPU 实图或材质质量排名。
3. 最后在真机用相同线性节点与固定机位复核：如果 beauty 已不同，先查光照遮挡、直接／间接光、探针及材质响应；如果仅 Output 后分离，再做统一的显示校准。不要一边修改曝光一边补光或换材质。比较方向光、局部反射等时，先保持显示端不变。曲线替换是否提高实际观感仍须同机位对照及独立目视。

依据（2026-12-27 核实）：[Blender 4.5 Color Management](https://docs.blender.org/manual/en/4.5/render/color_management.html)、[Three r186 色调映射源码](https://github.com/mrdoob/three.js/blob/r186/src/renderers/shaders/ShaderChunk/tonemapping_pars_fragment.glsl.js)、[线性目标与材质映射选择](https://github.com/mrdoob/three.js/blob/r186/src/renderers/webgl/WebGLPrograms.js)、[OutputShader](https://github.com/mrdoob/three.js/blob/r186/examples/jsm/shaders/OutputShader.js)。

**强制硬约束**：任何渲染后端、自定义 Shader、HDRI、AO 或 Tone Mapping 改动后，必须先跑 [`visual_pregate.py`](templates/.claude/skills/game-quality-pass/scripts/visual_pregate.py) 与下方的离线异常像素预检脚本（完整门禁流程见 [02 视觉反负优化四道门](02-verification-and-playtesting.md#visual-anti-regression-gates)）。AI 没有眼睛，常把材质丢失的洋红（`#FF00FF`）、法线除零导致的 `NaN` 死黑块或未标定 Bloom 引发的全屏泛白放进交付物；以下 `numpy`/`Pillow` 自检脚本可在无头 CI 或提审前毫秒级阻断这四类事故：

```python
#!/usr/bin/env python3
"""Offline render sanity & quantile pre-gate: magenta, NaN black blocks, whiteout, and P5 gray lift."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
from PIL import Image

def analyze_frame(rgb: np.ndarray, block: int = 8) -> dict[str, float]:
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    magenta = (rgb[..., 0] > 240) & (rgb[..., 1] < 20) & (rgb[..., 2] > 240)
    h, w, _ = rgb.shape
    bh, bw = h // block, w // block
    dead_blocks = 0.0
    if bh > 0 and bw > 0:
        zero_px = rgb[: bh * block, : bw * block].max(axis=-1) == 0.0
        dead_blocks = float(zero_px.reshape(bh, block, bw, block).all(axis=(1, 3)).mean() * 100.0)
    p5, p50, p95 = (float(np.percentile(lum, q)) for q in (5, 50, 95))
    return {
        "p5": round(p5, 2), "p50": round(p50, 2), "p95": round(p95, 2),
        "rms": round(float(lum.std()), 2),
        "magenta_pct": round(float(magenta.mean() * 100.0), 4),
        "dead_black_block_pct": round(dead_blocks, 3),
        "overexposed_pct": round(float((lum > 250.0).mean() * 100.0), 2),
    }

def evaluate_gate(cand_rgb: np.ndarray, base_rgb: np.ndarray | None = None) -> dict[str, object]:
    cand = analyze_frame(cand_rgb)
    reasons: list[str] = []
    if cand["magenta_pct"] > 0.05:
        reasons.append(f"missing_material_magenta: {cand['magenta_pct']}% > 0.05%")
    if cand["dead_black_block_pct"] > 1.0:
        reasons.append(f"nan_or_ssr_dead_black_blocks: {cand['dead_black_block_pct']}% > 1.0%")
    if cand["overexposed_pct"] > 18.0:
        reasons.append(f"fullscreen_overexposure_clip: {cand['overexposed_pct']}% > 18.0%")
    report: dict[str, object] = {"candidate": cand}
    if base_rgb is not None:
        base = analyze_frame(base_rgb)
        p5_lift = round(cand["p5"] - base["p5"], 2)
        rms_drop = round(((base["rms"] - cand["rms"]) / max(base["rms"], 1e-6)) * 100.0, 2)
        report["baseline"], report["deltas"] = base, {"p5_lift": p5_lift, "rms_drop_pct": rms_drop}
        if p5_lift > 15.0:
            reasons.append(f"p5_shadow_floor_gray_lift: +{p5_lift} > +15.0")
        if rms_drop > 20.0:
            reasons.append(f"rms_contrast_collapse: -{rms_drop}% > -20.0%")
    report["verdict"], report["reasons"] = ("FAIL" if reasons else "PASS"), reasons
    return report

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--baseline", type=Path)
    args = ap.parse_args()
    c_arr = np.asarray(Image.open(args.candidate).convert("RGB"), dtype=np.float32)
    b_arr = np.asarray(Image.open(args.baseline).convert("RGB"), dtype=np.float32) if args.baseline else None
    out = evaluate_gate(c_arr, b_arr)
    print(json.dumps(out, indent=2))
    sys.exit(0 if out["verdict"] == "PASS" else 1)
```

<a id="webgpu-vs-webgl2-ab"></a>

## 6. 先比较完整画面，再决定要不要隔离渲染后端

**留原管线，用同一批素材、灯光、输入和固定机位比较两套可交付配置。** 《雪线回波》第十批的 RTX 5070 三机位试验比较的是 WebGL2 原后处理与 Three r187 WebGPU 的 SSGI、TRAA、Bloom 组合。WebGPU 组合的 P95 为 10.2–10.3 ms，原组合为 10.3–13.0 ms；同一非作者在三组图左右互换后仍都偏好新组合，但原人物特写仍为 2/5。这回答「该试哪套画面」，不回答「API 本身省了多少」。若确需隔离后端，可用 r187 的 `forceWebGL` 尝试同一受支持的 TSL 图，固定格式与质量，记录实际后端和回退；图或效果不等价就标为管线比较。这次没有做同图换后端和整局验收。

**MRT 黑屏先验附件格式预算，不先减光效。** 同时查设备的 `maxColorAttachments` 和 `maxColorAttachmentBytesPerSample`。默认 32 bytes/sample 的实测配置放不进五个 RGBA16Float（40）；改成四个目标并把阈值 Bloom 移到合成后即跑通。反例：只将其中一张换成 RGBA8Unorm，存储少了，但两种格式的验证成本都是 8，五张仍是 40。可先保默认四目标的可移植路线；确需更多时，只有适配器支持才请求更高设备限制，并保留回退。

依据：[第十批本机固定机位记录](../../docs/collaboration/demo-trial-20261117.md#tenth-batch-ab-tests)（单次整套管线实测） · [r187 后端选项](https://github.com/mrdoob/three.js/blob/r187/src/renderers/webgpu/WebGPURenderer.js#L41-L70) · [WebGPU 限制](https://www.w3.org/TR/webgpu/#limits)及[格式成本](https://www.w3.org/TR/webgpu/#plain-color-formats)（一手规范）。

<a id="webgpu-tsl-production-lessons"></a>

## 7. 把 TSL 画面从三张测试图接进可玩场景

**目标：迁移后，转动镜头时光照仍贴在物体上，镜头边缘的反射消失时地面不会变黑。** 先保留旧管线作对照；在同一材质上固定灯光与几何，只转相机，检查主画面、法线缓冲和反射缓冲。再用同一段真实输入穿过室外干路面到室内湿地面：先关 SSR 保住底图，再单开 SSR，观察反射物移出屏幕时底图是否仍然成立。

1. **自定义法线先匹配空间。** Three r187 的 `normalNode` 结果会当作视图空间法线使用。世界空间三平面扰动应从几何法线 `normalWorldGeometry` 起算，然后转到视图空间并归一化；物体局部法线用 `transformNormalToView`。不要在 `normalNode` 内把已读取材质结果的 `normalWorld` 当几何输入。若材质开启 `vertexColors`，颜色节点结果还会乘几何顶点色。岩壁已靠顶点色压暗时，先去掉自定义颜色中重复的暗色乘数，再决定是否调灯。依据：[r187 法线构建](https://github.com/mrdoob/three.js/blob/r187/src/nodes/accessors/Normal.js#L70-L119)、[r187 材质颜色与法线入口](https://github.com/mrdoob/three.js/blob/r187/src/materials/nodes/NodeMaterial.js#L801-L906)。
2. **反射先保底，再扫镜头。** 保持底图与光照不变，先关 SSR，再只打开 SSR；沿相同路径转动或上下扫相机，查看可见的湿地面，不只挑一张静帧。反例：先把漫反射乘暗、再与 SSR 取最大值，射线没有贡献时底图仍被压黑。先用原底图加受材质控制的 SSR RGB，有环境回退时不要重复叠同一份环境高光；反射物接近采样边界时，逐渐降低反射贡献，再检查干湿材质是否仍有区分。不要用 `ssrPass.a` 充当通用命中权重：r187 在原始命中结果中写的是距离，随机路线的环境回退也可写非零值；内置命中边缘渐隐只在随机分支调用。需要测命中就单独输出遮罩。依据：[r187 SSR 命中、渐隐与回退](https://github.com/mrdoob/three.js/blob/r187/examples/jsm/tsl/display/SSRNode.js#L1198-L1249)、[官方 SSR 合成](https://github.com/mrdoob/three.js/blob/r187/examples/webgpu_postprocessing_ssr.html#L160-L175)。
3. **预热真实首用，而不是清点已分配对象。** 先记录每段交火第一次出现的玩家枪口焰、敌方投射物等效果；复用池与材质，再用该段实际相机、灯光、图层、渲染目标与 MRT 预热对应变体。挂在场景树上仍不够：r187 默认 `compileAsync` 走绘制列表，`visible=false` 的对象和被相机剔除的对象不入列。让代表对象在加载时有机会走同一渲染路径，恢复状态后，从新页面用相同输入重跑首战和后续首次交火；分开报预热耗时、首用长帧和稳态长帧，关掉截图再测。等待几个浏览器帧不能替代覆盖复查。依据：[r187 编译入口](https://github.com/mrdoob/three.js/blob/r187/src/renderers/common/Renderer.js#L947-L1056)、[绘制列表筛选](https://github.com/mrdoob/three.js/blob/r187/src/renderers/common/StandardDrawingPipeline.js#L169-L218)。
4. **资产和输入验真实动作。** 角色减面绑定后，用侧面及握持特写验掌位、枪托和落脚，连续看起停、蹲姿或换弹，而非只看背影；第一人称武器按实际最近视距单独判断。若 Windows 无头自动化必须使用 Pointer Lock 替身，结果只证明游戏对替身事件的响应；真实浏览器的锁定、退出和降级仍要独立验。粒子需要可变尺寸时，用实例化朝相机四边形替代原生点图元；MRT 格式和通道配对见[第 6 节](#webgpu-vs-webgl2-ab)。依据：[WebGPU 点图元光栅化](https://www.w3.org/TR/webgpu/#rasterization)。
5. **1P 视图臂材质槽显式拆分、逐像素重心 UV 烘焙与建筑体净空退让**：由全身网格裁切生成的第一人称手臂若保留单一共享材质槽，整副手套会被误染成外套灰蓝色且产生错乱高光；编译期应显式拆分为双材质槽（例如 `[VP_ParkaSleeve, VP_TacticalGloves]`），移除强加的指关节硬块贴片盒体，并将袖口橙色反光带由逐三角面二值着色改为**逐像素重心坐标 UV 栅格化**以消除近距锯齿。同步地，户外地貌巨岩与随机散点碰撞体必须把避难舱、机房掩体等建筑占地列入显式排除区间，防止岩石模型与隐形碰撞盒切入室内堵死通行。

**已用在哪里**：[《雪线回波》第 11 批](../../docs/collaboration/demo-trial-20261117.md#eleventh-batch-webgpu-remake)把管线和绑定角色接进独立可玩副本，静帧盲评两胜两平，却没检出用户实玩指出的错误握姿、随俯仰移动的反射截断和卡顿。[第 12 批](../../docs/collaboration/demo-trial-20261117.md#twelfth-batch-aaa-gates)加入俯仰扫线、不同姿态的握持和脚底检查，并覆盖后段战区的效果预热。复测记录显示俯仰扫线过关，关截图跑到第 3 阶段的稳态战斗未记录到超过 50 ms 的长帧。不能把这些结果归给单一手段，也还未验证第 4 阶段撤离结算、真人操控或其他硬件，不据此替换原默认。

<a id="three-r187-webgpu-template"></a>
<a id="aaa-webgpu-physical-pbr-baseline"></a>

## 8. 3A 级 WebGPU / Three.js `r186+` 七大支柱 Physical PBR 统一渲染基线

**✅ 新建或重构写实／高质感 Web3D 游戏统一对齐以下七大支柱 Physical PBR 基线（`three@0.186+` `WebGPURenderer` + TSL `RenderPipeline`），严禁把「有阴影＋开了 Bloom」的纯色几何白盒冒充 3A 管线。** 下表整合 Three.js `r180–r187` 源码契约、[Nano Banana 3A 资产管线](assets/nano-banana-3a-pipeline.md)以及三大案例仓（`Star-Rush-Reborn` RTX 5070 实机与 `MOBA-Like` 双后端实测）的一手参数边界：

| 渲染支柱 | 推荐 API 与推荐起手区间（`three@0.186+`） | 硬红线与实证踩坑反例 |
|---|---|---|
| **1. PMREM IBL 环境光** | `HDRLoader`（`r180+` 替代 `RGBELoader`）读 `.hdr` → `await renderer.init()` 后同步调 `pmrem.fromEquirectangular(hdrTex)`，保留输出 target；生成器用完即释放，原图仅在没有背景等消费者时释放；太阳辐射峰 `Y_max ≈ 8..16`、下半球 `P10 <= 0.05` | **严禁拿 8 位 PNG/JPG 直喂 `PMREMGenerator`**（高光被钳死在 `<= 1.0`，清漆车身与金属枪身瞬间死灰，触发 [§13 反玩具 `<= 4.0` 红线](#anti-toy-blind-eval-and-render-gate)）；`MOBA-Like` 实测 SwiftShader 软件 WebGL2 下全局 `scene.environment` 会对 `100%` 哑光地面跑 16-tap CubeUV（5 次冷启烟雾慢 `+50–60 s` 且 `P5` 抬灰 `+4.43`），软件 CI 回退档应改为仅英雄／建筑／金属材质按需绑定 `material.envMap`（`envMapIntensity = 0.30..0.65`） |
| **2. ACES Filmic 色调映射** | 户外／战术／竞速默认 `THREE.ACESFilmicToneMapping`（`4`，`toneMappingExposure = 0.95..1.10`）；严苛固有色审视用 `THREE.NeutralToneMapping`（`7`）；技能预警圈与世界空间准星强制 `material.toneMapped = false` | 实机截图须满足暗部黑电平 `sRGB P5 <= 28`、动态跨度 `P95 - P5 >= 110`；严禁误写 `THREE.PBRNeutralToneMapping`（`undefined`）或未压低半球底光就盲套 `AgXToneMapping` |
| **3. 间接光专属 SSAO / GTAO** | 单采样不透明预通道 `prePass` 输出 `normalView` + `depth` → `ao(depth, normal, camera)`（`resolutionScale = 0.5`，世界半径 `radius = 0.25..0.6 m`）→ **`rtt(denoise(...))` 离屏物化一次** → `scenePass.contextNode = builtinAOContext(aoRtt.sample(screenUV).r)` | **严禁把屏幕 AO 直接乘在最终已受光 `sceneColor` 上**（会把太阳直射高光面一并抹黑成煤灰圈）；`DenoiseNode` 属 `TempNode`（无 `.sample()` 方法，若直连 `denoised.r` 会在主场景每个过绘制片元内重复执行 17-tap 双边核），须经 `rtt()` 物化为单次离屏纹理；传 `MRT normalView` 约 `52` 次采样／像素，传 `normalNode = null` 则飙至 `~188` 次／像素 |
| **4. 软阴影与分级 CSM** | `renderer.shadowMap.type = THREE.PCFShadowMap`（`r186+` 原生内置 5 点 Vogel 圆盘＋逐像素 IGN 旋转＋4-tap 硬件 PCF＝等效 `20` tap 软阴影，由 `shadow.radius = 1.5..2.5` 控制）；`> 40 m` 场地挂 `CSMShadowNode`（`cascades: 3`，`mode: 'practical'`，`maxFar: 140..180`，`fade: true`） | **`THREE.PCFSoftShadowMap` 自 `r186` 起已正式弃用**；`CSMShadowNode` 仅限 `WebGPURenderer`（`WebGLRenderer` 回退档须切 `CSM`），且须配 `bias = -0.0005`、`normalBias = 0.02 m` 防自阴影摩尔纹与脚底浮空（Peter-Panning） |
| **5. 选择性泛光与大气散射** | 主通道 `scenePass.setMRT(mrt({ output, emissive }))`（`2 × rgba16float = 16 B/sample <= 32 B/sample` 默认上限）→ `bloom(scenePass.getTextureNode('emissive'), 0.35, 0.4, 0.0)`；天空用 Preetham `SkyMesh` 锁同一归一化太阳向量，远景挂 `scene.fogNode = fog(horizonColor, exponentialHeightFogFactor(density, height))` | **严禁对全屏 `output` 跑低阈值（`< 0.8`）泛光**（亮色水泥路面与 HUD 瞬间泛白）；`SkyMesh.sunPosition`、`DirectionalLight.position` 与程序 IBL 太阳方位余弦夹角必须 `>= 0.98`，高度指数雾只退晕远景中低空，不得把近景暗部 `P5` 垫高成白雾 |
| **6. GPU Instancing 与合批** | 同网格重复 `>= 8` 件（树木、护栏、弹壳、朝相机软粒子四边形）强制用 `THREE.InstancedMesh`（或 TSL `instancedArray` 计算裁剪）；共享图集／材质的异构模块化建筑／岩石（`10..200` 种）装入 `THREE.BatchedMesh`（`perObjectFrustumCulled = true`） | 桌面单帧 Draw Calls 预算 `<= 150`（移动端 `<= 100`）；严禁用数百个独立 `new THREE.Mesh()` 逐棵摆树或逐块拼墙 |
| **7. KTX2 双轨与 Physical PBR** | `baseColor`/`emissive` 走 `ETC1S + SRGBColorSpace`；`normal` 与 `ORM (R=AO, G=Roughness, B=Metalness)` 强制走 `UASTC + Zstd + LinearSRGBColorSpace`；只有两路采样本就使用同一套坐标时才复用 UV 属性；保留已有的烘焙展开，勿以平铺材质 UV 覆盖；仅主角车漆／武器机匣／湿水洼升 `MeshPhysicalNodeMaterial`（`clearcoat` / `ior` / `anisotropy`） | **法线贴图严禁走有损 `VP8` WebP 或 `ETC1S`**（`Star-Rush-Reborn` 实测有损 VP8 `quality=88` 的 4:2:0 色度下采样令玄武岩法线 `5.81%` 纹素偏离单位模长，切无损 `VP8L`／`UASTC` 后降至 `0.0000`）；哑光大地形保持 `MeshStandardNodeMaterial`，避免全场景无差别开 Clearcoat 双层镜面 |

### 天空有色带，是否要重做环境光？

**先看色带是否已经写进天空贴图。** 固定镜头、曝光与太阳方向，把同一片无建筑的天空投影回等距柱状源图；若阶梯边缘位置吻合，先查导出器的通道精度，不要先加 Bloom、抖动或提高分辨率。FPS 庭院的旧导出把暗于阈值的 RGBE 尾数从 8 位压成 16 档；原版真实 GPU 帧与 CPU 重建的最强一成边缘重合约 96%。对同母版两份 HDR 用 Three r186 实际解码，最亮通道同为 8.65625、峰值位置相同，低于 1 的区域却有逾 207 万个纹素的 RGB 值不同。太阳峰值通过不能代替对天空渐变的检查；数值有差异也不等于每个纹素都有肉眼可见的色带。

**只改渐变时，锁住照明；改了时段、太阳方向或颜色时，再同步更新照明。** 默认用同一母图驱动背景和环境光，不必长期放两张。要单独验证渐变时，让场景照明（`scene.environment` 或材质 `envMap`）继续引用原 PMREM 输出，强度不变；只有可见背景（`scene.background` 或本例自定义穹顶）换同母版的正常精度导出。新图未就绪时仍显示旧图；切换成功且最后一个消费者不再采样旧源时才释放它，PMREM 输出留到照明停用。该例文件从 0.71 MB 增至 2.92 MB，但两张图各解码为 2048×1024 RGBA16F，即各 16 MiB；并存时才多一份源数据，这不是实测显存。案例的绑定、回退与释放已过 CPU 测试，尚无新版 GPU 对照。若金属倒影或漫反射也出现偏色，保留旧照明只适合定位，不能当最终方案。

依据（2026-12-27）：[案例导出器与精度开关](https://github.com/dbvv1/FPS-Like/blob/0dd67b16eff6bbc9187d8bc340139ad1e47a92ed/tools/pbr-pipeline/build_pbr_family.py#L413-L438) · [可复现候选与就绪条件](https://github.com/dbvv1/FPS-Like/blob/0dd67b16eff6bbc9187d8bc340139ad1e47a92ed/tools/pbr-pipeline/LOCAL_SKY_RGBE8.md) · Three r186 [HDR 解码布局](https://github.com/mrdoob/three.js/blob/r186/examples/jsm/loaders/HDRLoader.js#L409-L440)、[独立 PMREM 目标](https://github.com/mrdoob/three.js/blob/r186/src/extras/PMREMGenerator.js#L258-L304)。同类取舍见 [Unreal Sky Light](https://dev.epicgames.com/documentation/en-us/unreal-engine/sky-lights-in-unreal-engine)：捕获场景可让光照随天空更新，指定 cubemap 则可单独固定光源。

### 湿地出现一条白带：该调灯、粗糙度还是曝光？

**先找哪束光落在了不该亮的地方。** 在灯光改动前后的同一玩家机位圈出白带，另圈本来就想照亮的墙柱及另一块湿地。用 Cycles **Light Groups** 给实际灯、虚拟补光、世界环境和其余自发光表面分组；输出未降噪的 32 位多层 EXR。在同一批像素上按场景线性 RGB 加回各组，先检查能否还原 Combined，再比较各组的改动量。AgX 后的 PNG 供目视，不可直接相加或用亮度百分比反推光源功率。

泵站场景实测（Blender 4.3.2 CPU，640×360，96 spp，固定镜头）：左棚地面白带的 363 个像素，改灯后平均线性亮度 Y 从 0.0651 升到 0.3856。新版中冷色返光卡占 45%，移到梁下的第一盏工作灯占 39%，太阳只占 0.1%。两灯合计解释新旧**净增长**的 98.7%；它们同时影响墙与地，但并非把所有湿地都照白了：

| 同机位区域 | 新灯全开 Y | 从线性通道减去冷卡和第一灯 | 真实关闭两灯再渲 Y |
|---|---:|---:|---:|
| 左棚白带 | 0.38557 | 0.06366 | 0.06280 |
| 希望保留层次的棚下墙面 | 0.10957 | 0.04200 | 0.04179 |
| 右侧湿区 | 0.06134 | 0.06109 | 0.06111 |

**关灯是反证，不是成品方案。** 应保留实际灯罩避开钢梁的安装修复，先试减少虚拟冷卡与工作灯在地面的照射重叠，同时守住墙柱的可读性；不必为了左侧光带压暗整院或重画湿区。后续灯光作者据此停用虚拟返光卡，保留工作灯与真实灯罩，另选侧向直射太阳来组织投影。这是下一版的制作选择，不是此测量对新版本或实机画质的证明。光组包含该光源在当前几何、材质下的直接和间接贡献；移动灯位、改粗糙度、换遮挡后必须重新渲染。离线光组归因也不能代替实时引擎复核。

复测自己的场景：保留相机、帧号、场景线性工作色域和采样设置，另渲一帧仅将怀疑灯的能量归零。用 [EXR 区域比较脚本](../../scripts/research/cycles-lightgroup-roi.py) 读取两帧（NumPy、OpenEXR 3.5.5；左上为原点的归一化凸多边形，Y 系数适用于线性 Rec.709/sRGB 原色）：

```sh
python scripts/research/cycles-lightgroup-roi.py full.exr --roi '.028,.65096;.16,.5942;.16,.6062;.028,.66296' --drop COOL,L1 --off two-lights-off.exr
```

版本与边界：光组在 [Blender 3.2 的 Cycles 发布说明](https://developer.blender.org/docs/release_notes/3.2/cycles/) 中引入。它来自渲染器按光源分组的 Combined 通道，不是材质 Shader AOV，也不自动生成 Three.js 的实时通道。检查本次白带里全部组相加与 Combined 的平均 RGB 绝对误差为 4.5×10⁻⁸；与独立重拍略有差异，不代表每个像素严格相等。

依据（2026-12-27）：[Blender LTS：光组、世界光和通道](https://docs.blender.org/manual/en/4.5/render/layers/passes.html#light-groups)、[线性光叠加与显示变换](https://docs.blender.org/manual/en/4.5/render/color_management.html)、[Blender Studio：按镜头和场景方位设计照明](https://studio.blender.org/tools/pipeline-overview/shot-production/lighting)。实际检验为同一泵站场景的三次离线渲染，未使用他人电影素材。

### 同一块地坪摆两次，为什么棚下的阴影跑到了露天？

**材质可以重复，烘焙光照要归到具体摆放位置。** 地坪模块可共享几何和可平铺的底色；棚下和露天地坪却需要不同的光照图块。把「摆放 ID → 图集、矩形」随场景导出：先用第二套 UV 定位模块表面，再用矩形的缩放和偏移选图块。有 `TEXCOORD_1` 只证明有这组坐标，不证明两个摆放会读不同的图块。

在 Three.js 中，**只克隆材质还不够**：`MeshStandardMaterial.clone()` 仍引用同一个 `lightMap`。给两个普通 `Mesh` 分别设偏移时，可各用一份材质和一份 `atlas.clone()`；纹理对象共享同一个像素源，但 `channel = 1`、`repeat` 和 `offset` 可单独设置。如果是一个实例化 draw，不能给每个实例改同一个纹理矩阵；需把矩形作为实例属性送给着色器，或在静态展开合批时将它写入各摆放的烘焙 UV。移动棚或地坪之后，坐标正确也不能让旧阴影跟着更新。

![同网格的两块地坪分别位于百叶棚下和露天。共享纹理变换时，两者的阴影随最后一次绑定一起变化；按摆放区分后，只有棚下保留条纹。](../../docs/img/lightmap-per-placement.jpg)

**验证时把绑定顺序也反过来。** Blender 4.3.2 Cycles 在一张 512×256 浮点图中烘出两块地坪的漫反射光照；另导出的 GLB 用两个节点引用同一网格。Three 0.186.1 实际导入后，每块取 128×128 个位置，按 WebGL 材质实际生成的光照 UV 矩阵在 CPU 采样。共用纹理时，后绑露天就一起变亮，后绑棚下就一起出现条纹；错位的一块有 15,689 / 16,384 个位置与其正确图块的线性值相差超过 0.01。给每件独立变换并选对 UV 后，两种顺序均逐点对齐。

**还要看阴影方向，平均亮度抓不出 UV 通道选错。** 保持正确图块，只将光照采样从 `channel = 1` 切到 `0`：原版 WebGL 程序参数从 `uv1` 切到 `uv`。此夹具的底色 UV 刻意转了 90°，棚下条纹也随之转向；两块地坪各自的采样值排序后都与正确结果完全相同。验收应对齐实际百叶或门框的影子，而非只核直方图。这是 CPU 绑定与采样检验，未跑 GPU；夹具为便于辨认而烘入直射光，不应在游戏里对它重复补光。

依据（2026-12-27）：Three r186 [材质复制保留 lightMap 引用](https://github.com/mrdoob/three.js/blob/9b4a2ac29c63ccb43fd51c5661f2f873ac2c39b8/src/materials/MeshStandardMaterial.js#L414-L426)、[程序按纹理 channel 决定光照 UV](https://github.com/mrdoob/three.js/blob/9b4a2ac29c63ccb43fd51c5661f2f873ac2c39b8/src/renderers/webgl/WebGLPrograms.js#L269-L279)、[顶点着色器对光照 UV 应用纹理矩阵](https://github.com/mrdoob/three.js/blob/9b4a2ac29c63ccb43fd51c5661f2f873ac2c39b8/src/renderers/shaders/ShaderChunk/uv_vertex.glsl.js#L15-L21)；跨引擎对照：[Unity 6 按 Renderer 保存 lightmapScaleOffset](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Renderer-lightmapScaleOffset.html)（文档，未运行 Unity）。

### 大模型在 `three@0.180–0.187` 最常写错的六类过时／幻觉 API

1. **幻觉常量 `THREE.PBRNeutralToneMapping`（实为 `undefined`）**：Three.js 真实导出名为 **`THREE.NeutralToneMapping`（`7`）** 与 **`THREE.ACESFilmicToneMapping`（`4`）**，写错属性名会导致 `renderer.toneMapping = undefined` 静默失灵。
2. **`FXAA` 误跑在线性 HDR 空间**：`THREE.RenderPipeline`（`r183+` 替代 `PostProcessing` 与 `EffectComposer`）默认 `outputColorTransform = true`，会在 `outputNode` **之后**才执行色调映射与 sRGB 转换；接 `fxaa()` 时必须显式设 **`pipeline.outputColorTransform = false`** 并包裹 **`fxaa(renderOutput(hdrColor))`**，否则高光边缘抗锯齿失效且泛光火萤扩散。
3. **已弃用的异步预过滤与纹理解码入口**：`r180+` 已将 `RGBELoader` 更名为 **`HDRLoader`**，并弃用 `KTX2Loader.detectSupportAsync()`；`r181+` 弃用 `pmrem.fromEquirectangularAsync()`／`fromSceneAsync()`——统一在 **`await renderer.init()` 之后**调用同步方法。
4. **已弃用的软阴影与雾函数**：`r186` 弃用 `THREE.PCFSoftShadowMap`（合并入 Vogel 20-tap **`THREE.PCFShadowMap`**）及 `GTAONode.distanceExponent`；`r172+` 弃用 `densityFog()`／`rangeFog()`，统一改写为 **`fog(color, densityFogFactor(d))`** 或 **`fog(color, exponentialHeightFogFactor(d, h))`**。
5. **链式后处理与旧内置变量移除**：`#29187` 移除 `scenePassColor.fxaa()` 链式写法，统一从 `three/addons/tsl/display/` 导入纯函数 `ao()`、`denoise()`、`bloom()`、`fxaa()`；`THREE.Clock` 改用 **`THREE.Timer`**（非活跃标签页兼容按需调 `timer.connect(document)`）。
6. **漏绑 `uv1` 致 `aoMap` 静默失效**：Three.js 标准与节点 PBR 材质默认在 `uv` 采样 `roughnessMap`/`metalnessMap`，而在 **`uv1`** 采样 `aoMap`；单张 `ORM` 贴图若未执行 `geometry.setAttribute('uv1', geometry.attributes.uv)`，腔体环境光遮蔽会静默归零或读错坐标。

### 可直接接入项目的 `three@0.186+` 七大支柱 Physical PBR 生产骨架

以下模块已在 Node 22 + `three@0.186.1`（`three/webgpu`、`three/tsl` 与 `three/addons`）下完成真实符号导入、节点图构造、`BatchedMesh` 几何打包与 `uv1` 零拷贝绑定校验（完整浏览器 WebGPU 设备初始化与真机帧率需在目标硬件浏览器独立实测，离线阶段标为「未验证」），同时严格守住 W3C 默认 `<= 32 B/sample` MRT 附件预算（`prePass` `8 B/sample`，`scenePass` `16 B/sample`）：

```js
import * as THREE from 'three/webgpu';
import {
  pass, mrt, output, emissive, normalView, renderOutput, rtt,
  builtinAOContext, screenUV, fog, exponentialHeightFogFactor, color
} from 'three/tsl';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { denoise } from 'three/addons/tsl/display/DenoiseNode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { CSMShadowNode } from 'three/addons/csm/CSMShadowNode.js';
import { SkyMesh } from 'three/addons/objects/SkyMesh.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

/** 零额外顶点缓冲绑定单张线性 ORM (R=AO->uv1, G=Roughness->uv, B=Metalness->uv) */
export function bindZeroCopyOrmAndPhysicalMaterial(root, { allowClearcoat = false } = {}) {
  root.traverse((obj) => {
    if (!obj.isMesh || !obj.geometry) return;
    const uvAttr = obj.geometry.getAttribute('uv');
    if (uvAttr && !obj.geometry.getAttribute('uv1')) {
      obj.geometry.setAttribute('uv1', uvAttr);
    }
    obj.castShadow = true;
    obj.receiveShadow = true;
    if (allowClearcoat && obj.userData.heroClearcoat === true && obj.material) {
      const src = obj.material;
      obj.material = new THREE.MeshPhysicalNodeMaterial({
        map: src.map ?? null,
        normalMap: src.normalMap ?? null,
        roughnessMap: src.roughnessMap ?? null,
        metalnessMap: src.metalnessMap ?? null,
        aoMap: src.aoMap ?? src.roughnessMap ?? null,
        aoMapIntensity: 0.85,
        roughness: src.roughness ?? 0.35,
        metalness: src.metalness ?? 0.8,
        clearcoat: 0.9,
        clearcoatRoughness: 0.12,
      });
    }
  });
}

/** 将共享材质图集的异构静态模块件（建筑立面/护栏/岩块）合并为单次 Multi-Draw BatchedMesh */
export function packStaticModularKitToBatchedMesh(geometries, placements, sharedMaterial) {
  let maxVerts = 0;
  let maxIndices = 0;
  for (const g of geometries) {
    const uvAttr = g.getAttribute('uv');
    if (uvAttr && !g.getAttribute('uv1')) g.setAttribute('uv1', uvAttr);
    maxVerts += g.attributes.position.count;
    maxIndices += g.index ? g.index.count : g.attributes.position.count;
  }
  const batched = new THREE.BatchedMesh(placements.length, maxVerts, maxIndices, sharedMaterial);
  batched.perObjectFrustumCulled = true;
  batched.sortObjects = true;
  batched.castShadow = true;
  batched.receiveShadow = true;

  const geomIds = geometries.map((g) => batched.addGeometry(g));
  const mat4 = new THREE.Matrix4();
  for (const item of placements) {
    const instId = batched.addInstance(geomIds[item.geometryIndex]);
    mat4.compose(item.position, item.quaternion, item.scale);
    batched.setMatrixAt(instId, mat4);
  }
  return batched;
}

/** 构建对齐 3A 七大支柱的 WebGPU Physical PBR 舞台 */
export async function createAaaPhysicalPbrStage(canvas, scene, camera, opts = {}) {
  const {
    hdrUrl = '/assets/env/coast_golden_2k.hdr',
    basisPath = '/basis/',
    sunDirection = new THREE.Vector3(0.52, 0.42, -0.74).normalize(),
    isSoftwareFallback = false,
    arenaMaxFar = 160,
  } = opts;

  const renderer = new THREE.WebGPURenderer({ canvas, antialias: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap; // r186+ 20-tap Vogel + IGN 软阴影
  await renderer.init();

  // 1. KTX2 (UASTC/ETC1S) + Meshopt 引擎无关资产加载链
  const ktx2 = new KTX2Loader().setTranscoderPath(basisPath).detectSupport(renderer);
  const gltfLoader = new GLTFLoader().setKTX2Loader(ktx2).setMeshoptDecoder(MeshoptDecoder);

  // 2. 大气瑞利/米氏散射天空盒 + 高度指数退晕雾（与主太阳光严格同向）
  const sky = new SkyMesh();
  sky.scale.setScalar(10000);
  sky.turbidity.value = 2.2;
  sky.rayleigh.value = 1.15;
  sky.mieCoefficient.value = 0.0045;
  sky.mieDirectionalG.value = 0.82;
  sky.sunPosition.value.copy(sunDirection);
  scene.add(sky);
  scene.fogNode = fog(color(0x9bb2c9), exponentialHeightFogFactor(0.0018, 22.0));

  // 3. 真浮点 HDR -> PMREM GGX VNDF 预过滤 IBL（软件渲染回退档禁挂全局重度 CubeUV）
  const pmrem = new THREE.PMREMGenerator(renderer);
  const hdrTex = await new HDRLoader().loadAsync(hdrUrl);
  const envRT = pmrem.fromEquirectangular(hdrTex);
  hdrTex.dispose();
  pmrem.dispose();
  if (!isSoftwareFallback) {
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.65;
  }

  // 4. 主太阳光 + 3 级 Practical CSM 级联软阴影
  const sunLight = new THREE.DirectionalLight(0xfff1dc, 3.2);
  sunLight.position.copy(sunDirection).multiplyScalar(120);
  sunLight.castShadow = true;
  sunLight.shadow.mapSize.set(2048, 2048);
  sunLight.shadow.radius = 2.0;
  sunLight.shadow.bias = -0.0005;
  sunLight.shadow.normalBias = 0.02;
  const csm = new CSMShadowNode(sunLight, { cascades: 3, maxFar: arenaMaxFar, mode: 'practical' });
  csm.fade = true;
  sunLight.shadow.shadowNode = csm;
  scene.add(sunLight);

  // 5. RenderPipeline: 半分辨率 GTAO 仅作用于间接光 + 单遍 Emissive 选择性泛光 + 显示域 FXAA
  const pipeline = new THREE.RenderPipeline(renderer);
  pipeline.outputColorTransform = false; // 必须先 renderOutput 到 sRGB 再跑 FXAA

  const scenePass = pass(scene, camera);
  scenePass.setMRT(mrt({ output, emissive })); // 2 x rgba16float = 16 B/sample <= 32 B

  let aoRtt = null;
  if (!isSoftwareFallback) {
    const prePass = pass(scene, camera, { samples: 0 });
    prePass.transparent = false;
    prePass.setMRT(mrt({ output: normalView })); // 1 x rgba16float = 8 B/sample
    const preDepth = prePass.getTextureNode('depth');
    const preNormal = prePass.getTextureNode();
    const aoPass = ao(preDepth, preNormal, camera);
    aoPass.resolutionScale = 0.5;
    aoPass.radius.value = 0.4;
    // DenoiseNode 为 TempNode，必须经 rtt() 离屏物化一次，避免在主场景过绘制片元内重复跑 17-tap 核
    aoRtt = rtt(denoise(aoPass.getTextureNode(), preDepth, preNormal, camera));
    scenePass.contextNode = builtinAOContext(aoRtt.sample(screenUV).r);
  }

  const hdrLit = scenePass.getTextureNode('output');
  const selectiveBloom = bloom(scenePass.getTextureNode('emissive'), 0.35, 0.4, 0.0);
  pipeline.outputNode = fxaa(renderOutput(hdrLit.add(selectiveBloom)));

  const timer = new THREE.Timer();
  timer.connect(document);
  renderer.setAnimationLoop((timestamp) => {
    timer.update(timestamp);
    const dt = Math.min(timer.getDelta(), 0.05);
    scene.userData.onTick?.(dt);
    pipeline.render();
  });

  return {
    renderer,
    pipeline,
    gltfLoader,
    ktx2,
    sunLight,
    csm,
    envTexture: envRT.texture,
    dispose() {
      renderer.setAnimationLoop(null);
      timer.dispose();
      aoRtt?.dispose();
      csm.dispose();
      ktx2.dispose();
      envRT.dispose();
      pipeline.dispose();
      renderer.dispose();
    },
  };
}
```

**依据**：[Three.js 官方 Migration Guide（r171–r186，2026-12-04 更新）](https://github.com/mrdoob/three.js/wiki/Migration-Guide)、[`CSMShadowNode` 文档](https://threejs.org/docs/pages/CSMShadowNode.html)、[`GTAONode` 源码契约](https://threejs.org/docs/pages/GTAONode.html)、[`RenderPipeline` 后处理架构指南](https://threejsresources.com/webgpu/post-processing)、[Khronos PBR Neutral 规范](https://www.khronos.org/news/press/khronos-pbr-neutral-tone-mapper-released-for-true-to-life-color-rendering-of-3d-products) 及 `three@0.186.1` 发行包源码与 `Star-Rush-Reborn`（RTX 5070 `92.25 FPS`）／`MOBA-Like` 双端实证；核实截至 2026-12-10。

<a id="ai-technical-art-shaders"></a>

## 9. 单人程序的 AI 技术美术：信号包络、TSL 战斗着色器与贴花隔离

**✅ 给 AI 下达特效与 Shader 需求时，禁止写“更有打击感／更炫酷”，必须写成受时间包络、屏幕空间导数（`fwidth`）与色调映射豁免约束的数学函数。** 没有美术人员时，AI 生成的战斗 VFX 最常犯三类错误：① 用线性透明度渐变画半透明大圆盘，既糊又吞掉地面与角色轮廓；② 在复杂森林地表铺满高频噪点，同时又让技能预警圈走场景 `AgX`/`ACES` 色调映射，高光滚落把红蓝技能圈压成死灰；③ 用无过滤的体积贴花把地面 AoE 印到角色裤腿、第一人称枪管或薄墙背面。

### 视觉直觉到确定性数学包络的翻译表

| 战斗视觉阶段 | 直观体验目标 | AI 可精确实现的数学包络（归一化或真实秒 $t$） | 案例实证锚点 |
|---|---|---|---|
| **施法前摇预警（Windup）** | 危险边界第一帧即锁死真实判定半径，内部波前随蓄力加速逼近外圈 | 外环固定在 $r = 1$；内部填充半径 $r_{\text{fill}}(p) = p^2(3 - 2p)$（$p \in [0,1]$），命中帧恰好推满外环 | `MOBA-Like` Veyra R 预警圈需区分「持续毒潭」与「倒计时爆发」（[02 盲看预警试验](02-verification-and-playtesting.md#handling-regression)） |
| **受击／开火瞬态冲击（Impulse）** | 极快起音（6–8 ms）抓眼球，随后指数平滑回落，无机械折返尖角 | $I(t) = (1 - e^{-t / \tau_{\text{atk}}}) \cdot e^{-t / \tau_{\text{dec}}}$（典型 $\tau_{\text{atk}} = 0.006\text{ s}$，$\tau_{\text{dec}} = 0.085\text{ s}$） | `FPS-Like` 枪口后坐恢复包络（[`render/weapon.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/render/weapon.ts#L45-L53)） |
| **锐利抗锯齿 SDF 边界** | 俯视远景不断线、贴脸近看无马赛克，同时兼容浅色石路与深色草地 | 屏幕导数宽度 $w = \max(\text{fwidth}(d), \epsilon)$，`1 - smoothstep(0, w, abs(d) - thickness)`；外衬深暗描边、内嵌高亮边 | `MOBA-Like` 双极性弹体遮罩（[`render/effects.ts` `lancetMask`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/effects.ts#L10-L38)） |
| **角色受击闪白（Rim Flash）** | 保留角色内部体积明暗，不糊成纯白剪影纸片 | 视图空间菲涅尔边缘 $F = (1 - \text{clamp}(\mathbf{N}_{\text{view}} \cdot \mathbf{V}_{\text{view}}, 0, 1))^{2.8}$，中心仅叠 $0.35 I(t)$、边缘叠 $1.2 I(t)$ | 兼容蒙皮网格且无需额外描边 Pass |
| **阵亡退场消融（Dissolve）** | 尸体退出碰撞后干净退场，边缘带窄灼烧带，无半透明排序闪烁 | 3D 位置哈希噪声 $n(\mathbf{x}) \in [0,1)$ 与阈值 $u \in [0,1]$ 比较；窄带 $n \in [u - 0.05, u]$ 叠加自发光 | 配合 `alphaTest` 或短尾停清理（[`brief.md` `minionDied`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/docs/brief.md)） |

### 地表“安静材质族”与后处理色调映射下的玩法提示保护

`MOBA-Like` 在引入森林走道（`forest-lane-v1`）初期曾遭遇**复杂地表吞没技能指示器**的典型可读性退化：一旦地面贴图含高频黑白碎石噪点，且全屏 Bloom 扫过亮色石板，半透明预警圈立刻糊进背景。经 [`B-MOBA-QUIET-PAIR-20261112`](../../docs/collaboration/local-jobs/B-MOBA-QUIET-PAIR-20261112.md) 实测确立三条硬隔离防线：

1. **地表低频化与漫反射明度封顶**：可行走主路（[`quiet-family.ts` `createLaneSurfaceTexture`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/quiet-family.ts#L20-L50)）禁用逐像素高频噪点，改用低频大块磨损石灰岩色板（主底色 `#c8bf98`，明度上限封顶在 sRGB `~0.82`，粗糙度 `>= 0.85`），并把立体地形起伏严格限制在模拟可行走带 `|z| <= 9 m`（`WALKABLE_HALF_DEPTH = 9`）之外。
2. **玩法指示器豁免色调映射（`toneMapped: false`）＋双极性轮廓**：`AgX` 与 `ACESFilmic` 会把高饱和纯色高光向白色或中灰压缩。所有技能范围圈、弹道侧翼与瞄准线必须显式设置 **`material.toneMapped = false`**、**`depthWrite = false`**，并在外沿同时绘制窄暗边（在浅灰石路上分离）与高亮内环（在深绿林地上分离）。
3. **泛光按图层白名单隔离**：如 [`selective-bloom.ts`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/selective-bloom.ts#L9-L36) 所示，仅将防御塔能量核心等发光体挂入 `CRYSTAL_BLOOM_LAYER = 1` 单独提取辉光，绝不对图层 `0` 的地表与角色跑低阈值全屏 Bright-Pass。

### Three.js `r187` TSL 完整战斗着色器与贴花接收层隔离实现

以下代码已在 `three@0.187.0` 严格模式下通过类型与节点图构建验证，涵盖**双极性抗锯齿扇形／圆环预警**、**受击 Fresnel 脉冲消融**与**防爬腿贴花池**：

```ts
import * as THREE from 'three/webgpu';
import {
  Fn, uv, uniform, color, float, vec2, vec3,
  length, dot, max, clamp, oneMinus, pow, smoothstep, mix, fwidth,
  normalView, positionViewDirection, positionWorld, sin
} from 'three/tsl';
import { DecalGeometry } from 'three/examples/jsm/geometries/DecalGeometry.js';

/** 1. 双极性抗锯齿 SDF 扇形/圆环预警材质（豁免 AgX/ACES 压灰，兼顾浅色石路与深色林地） */
export function createSkillTelegraphMaterial(teamHex = 0xf45b67) {
  const uProgress = uniform(0.0);                   // [0, 1] 施法前摇进度
  const uCosHalfAngle = uniform(Math.cos(Math.PI)); // 默认整圆；60° 锥形传 Math.cos(Math.PI / 6)
  const uTeamColor = uniform(color(teamHex));
  const uDarkBacking = uniform(color(0x14080c));

  const material = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  material.toneMapped = false; // 核心防线：防止场景色调映射把高饱和警戒色压灰

  material.colorNode = Fn(() => {
    const p = uv().mul(2.0).sub(1.0);
    const r = length(p);
    const aaR = max(fwidth(r), float(0.006));
    const outerDark = smoothstep(float(0.93), float(0.96), r);
    const innerBright = smoothstep(float(0.89), float(0.92), r)
      .mul(oneMinus(smoothstep(float(0.95), float(0.98), r)));
    const eased = uProgress.mul(uProgress).mul(float(3.0).sub(uProgress.mul(2.0)));
    const sweepFront = smoothstep(eased.sub(0.035), eased, r)
      .mul(oneMinus(smoothstep(eased, eased.add(aaR), r))).mul(0.85);
    const brightWeight = clamp(innerBright.add(sweepFront), 0.0, 1.0);
    return mix(
      mix(uTeamColor, uDarkBacking, outerDark.mul(0.78)),
      mix(uTeamColor, vec3(1.0, 0.96, 0.92), 0.55),
      brightWeight
    );
  })();

  material.opacityNode = Fn(() => {
    const p = uv().mul(2.0).sub(1.0);
    const r = length(p);
    const cosTheta = dot(p.div(max(r, float(1e-5))), vec2(0.0, 1.0));
    const aaR = max(fwidth(r), float(0.006));
    const aaA = max(fwidth(cosTheta), float(0.008));
    const mask = oneMinus(smoothstep(float(1.0).sub(aaR), float(1.0), r))
      .mul(smoothstep(uCosHalfAngle.sub(aaA), uCosHalfAngle.add(aaA), cosTheta));
    const eased = uProgress.mul(uProgress).mul(float(3.0).sub(uProgress.mul(2.0)));
    const rimAlpha = smoothstep(float(0.89), float(0.93), r).mul(0.80);
    const fillAlpha = float(0.14).add(oneMinus(smoothstep(eased.sub(aaR), eased.add(aaR), r)).mul(0.30));
    return mask.mul(clamp(max(rimAlpha, fillAlpha), 0.0, 0.94));
  })();

  return {
    material,
    setProgress: (p: number) => { uProgress.value = Math.max(0, Math.min(1, p)); },
    setHalfAngleRad: (rad: number) => { uCosHalfAngle.value = Math.cos(Math.max(0.05, Math.min(Math.PI, rad))); },
  };
}

/** 2. 角色受击 Fresnel 边缘冲击闪白 + 阵亡世界坐标噪声消融 */
export function createHitFlashDissolveMaterial(baseHex = 0x4b5d6b) {
  const uHitAgeSec = uniform(99.0); // 受击瞬间置 0，每帧累加 dt
  const uDissolve = uniform(0.0);   // [0, 1] 消融阈值
  const material = new THREE.MeshStandardNodeMaterial({ color: baseHex, roughness: 0.72, transparent: true });

  material.emissiveNode = Fn(() => {
    const t = max(uHitAgeSec, float(0.0));
    const impulse = clamp(
      float(1.0).sub(pow(float(2.7182818), t.negate().div(0.008)))
        .mul(pow(float(2.7182818), t.negate().div(0.095))),
      0.0, 1.0
    );
    const fresnel = pow(oneMinus(clamp(dot(normalView, positionViewDirection), 0.0, 1.0)), float(2.8));
    const n = sin(dot(positionWorld, vec3(12.9898, 78.233, 37.719))).mul(43758.5453);
    const noise01 = n.sub(n.floor());
    const burn = smoothstep(uDissolve.sub(0.06), uDissolve, noise01)
      .mul(oneMinus(smoothstep(uDissolve, uDissolve.add(0.015), noise01)));
    return vec3(1.0, 0.95, 0.88).mul(float(0.35).add(fresnel.mul(0.85)).mul(impulse).mul(2.2))
      .add(vec3(1.0, 0.42, 0.15).mul(burn.mul(3.0)));
  })();

  material.opacityNode = Fn(() => {
    const n = sin(dot(positionWorld, vec3(12.9898, 78.233, 37.719))).mul(43758.5453);
    return smoothstep(uDissolve, uDissolve.add(0.02), n.sub(n.floor()));
  })();
  return { material, uHitAgeSec, uDissolve };
}

/** 3. 投射贴花接收白名单与薄墙深度守卫（防技能圈爬角色裤腿、1P 枪身或穿透薄隔墙背面） */
export function projectIsolatedDecal(
  hitMesh: THREE.Object3D, hitPoint: THREE.Vector3, hitNormal: THREE.Vector3,
  projectorDir: THREE.Vector3, width: number, material: THREE.Material
): THREE.Mesh | null {
  if (!(hitMesh instanceof THREE.Mesh) || hitMesh.userData.decalReceiver !== true) return null;
  if (hitNormal.dot(projectorDir) > -0.35) return null; // 拒绝大掠射角竖向拉丝
  const rot = new THREE.Euler().setFromQuaternion(
    new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), hitNormal)
  );
  // 深度严格卡在 <=0.05 m：本仓实测 0.20 m 投影盒会包进相邻薄墙反向平面（见 B-CORE-PROJECTED-DECAL-RECEIVER-SOURCES-20261115）
  return new THREE.Mesh(new DecalGeometry(hitMesh, hitPoint, rot, new THREE.Vector3(width, width, 0.05)), material);
}
```

> **跨引擎等价核心片段（Unity URP ／ Godot 4）**：同一套 SDF＋`fwidth` 扇形预警与接收层隔离可直接迁往原生引擎——
> - **Unity URP HLSL**（Unlit Pass，关闭 Tonemapping 影响可走 UI/Overlay Camera 或 HDR 倍增前裁剪；Decal Projector 用 **`Rendering Layer Mask`** 仅勾选静态地面层，角色 SkinnedMeshRenderer 取消该 bit）：
>   `float2 p = IN.uv * 2.0 - 1.0; float r = length(p); float aa = max(fwidth(r), 0.006); float cosA = dot(p / max(r, 1e-5), float2(0, 1)); float mask = (1.0 - smoothstep(1.0 - aa, 1.0, r)) * smoothstep(_CosHalf - aa, _CosHalf + aa, cosA);`
> - **Godot 4 `shader_type spatial`**：声明 `render_mode unshaded, cull_disabled, depth_draw_never;`（`unshaded` 自动绕过场景光照，若开全屏 AgX/ACES 需控制发光幅值在 `[0, 1]` 线性域内）；贴花节点 `Decal` 将 **`cull_mask`** 设为仅匹配地面 `VisualInstance3D.layers`（例如 Layer 2），角色与武器留在 Layer 1，即可零代码杜绝贴花爬裤腿。

依据：[`B-CORE-PROJECTED-DECAL-RECEIVER-SOURCES-20261115`](../../docs/collaboration/local-jobs/B-CORE-PROJECTED-DECAL-RECEIVER-SOURCES-20261115.md)（Three `DecalGeometry` 与 Babylon `decalBuilder` 接收裁剪核查）· [`MOBA-Like` `effects.ts`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/effects.ts) · [`selective-bloom.ts`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/selective-bloom.ts)（2026-12-08 核实）。

<a id="gltfpack-ktx2-asset-pipeline"></a>

## 10. 离线资产构建配方：Meshopt 几何量化与 KTX2 色彩空间防反转

**✅ 选择 KTX2 后，漫反射／自发光先试 `ETC1S + sRGB`，法线／金属粗糙度先试 `UASTC + Linear + Zstd`；现有 PNG/JPEG 未必值得转换，严禁对整包贴图无脑跑同一条压缩命令。** AI 编写资产构建脚本时最常踩两个隐蔽大坑：① 把切线空间法线贴图错标为 `sRGB` 或压成低码率 `ETC1S`，导致伽马非线性扭曲单位法线长度、表面高光碎裂成马赛克；② 看到教程有 `toktx --normal_mode` 就直接套进标准 glTF 管线——该参数会把法线 `XY` 重排进 `RGB + Alpha` 双通道并丢弃 `Z`，而 Three.js 标准 `MeshStandardMaterial` / `MeshStandardNodeMaterial` 默认读取三通道 `RGB` 法线而不做双通道 `Z` 重建，上屏瞬间整面受光塌陷。

| 贴图语义槽位 | KTX2 编码格式 | 传输函数（OETF） | 压缩比／显存收益与必守防反转红线 |
|---|---|---|---|
| `baseColorTexture` / `emissiveTexture` | **BasisLZ / `ETC1S`**（近景英雄主角特写可升 `UASTC`） | **`sRGB`** | 磁盘体积小、GPU 实时转码 BC1/ETC2；漏标 `sRGB` 会令上屏固有色整体发白泛灰 |
| `normalTexture` | **`UASTC`（Level 2–4）+ Zstd（`18`）**（散图过渡期仅准用**无损 `VP8L` WebP / PNG**） | **`Linear`** | GPU 转码 BC7/ASTC 4×4；**标准 glTF 禁用 `--normal_mode` 且严禁有损 `VP8` WebP**（4:2:0 色度下采样实测破坏 `5.81%` 单位法线模长），统一 OpenGL `+Y` 朝上约定（DirectX `-Y` 须先翻转绿通道 G） |
| `metallicRoughnessTexture` / `occlusionTexture` | **`UASTC` + Zstd**（低频纯色块才试 `ETC1S`） | **`Linear`** | 物理标量通道（R=AO 读 `uv1`、G=Roughness 读 `uv`、B=Metalness 读 `uv`），几何体须零拷贝别名绑定 `uv1 = uv`；错标 `sRGB` 会将 `0.5` 中等粗糙度压成 `~0.21` 塑料镜面 |

可直接放入离线 `asset-pipeline/` 的批处理构建脚本（依赖 [`meshoptimizer` `gltfpack`](https://github.com/zeux/meshoptimizer/blob/master/gltf/README.md)、[`@gltf-transform/cli`](https://gltf-transform.dev/cli) 与 Khronos [`KTX-Software`](https://github.khronos.org/KTX-Software/ktxtools/ktx_create.html)；KTX-Software 4.3+ 新版推荐 `ktx create` 替代逐步弃用的 `toktx`）：

```bash
#!/usr/bin/env bash
set -euo pipefail
# 用法: ./build_web_glb.sh raw/field-technician.glb dist/assets/field-technician.opt.glb
IN_GLB="${1:?missing input .glb}"
OUT_GLB="${2:?missing output .glb}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

# 1. 限制单张贴图上限 2048，防止生成式 3D 导出的 4K 散图撑爆移动端/Web 显存
gltf-transform resize "$IN_GLB" "$TMP_DIR/01_resized.glb" --width 2048 --height 2048

# 2. 按语义槽位分流编码：法线与 ORM 强制走 UASTC (Linear 空间 + Zstd 超压缩)
gltf-transform uastc "$TMP_DIR/01_resized.glb" "$TMP_DIR/02_uastc.glb" \
  --slots "{normalTexture,occlusionTexture,metallicRoughnessTexture}" \
  --level 2 --rdo --rdo-lambda 2.0 --zstd 18

# 3. 漫反射与自发光走高压缩比 ETC1S (gltf-transform 按槽位自动锁定 sRGB 传输函数)
gltf-transform etc1s "$TMP_DIR/02_uastc.glb" "$TMP_DIR/03_ktx2.glb" \
  --slots "{baseColorTexture,emissiveTexture}" --quality 192

# 4. Meshopt 几何顶点缓存重排 + 网格/骨骼动画量化压缩 (-cc 高压，-kn 保留挂载锚点命名节点)
gltfpack -i "$TMP_DIR/03_ktx2.glb" -o "$OUT_GLB" -cc -kn

# 附：独立散装 PNG 直转 KTX2（不经 GLB 时使用 KTX-Software 4.3+ ktx create 显式锁色彩空间）
# 漫反射: ktx create --format R8G8B8A8_SRGB --encode basis-lz --generate-mipmap albedo.png albedo.ktx2
# 法线图: ktx create --format R8G8B8A8_UNORM --assign-tf linear --encode uastc --uastc-quality 2 --zstd 18 --generate-mipmap normal_gl.png normal.ktx2
```

依据：[Khronos KTX Artist Guide](https://github.com/KhronosGroup/3D-Formats-Guidelines/blob/main/KTXArtistGuide.md) · [`ktx create` 官方手册](https://github.khronos.org/KTX-Software/ktxtools/ktx_create.html) · [`gltfpack` 文档](https://github.com/zeux/meshoptimizer/blob/master/gltf/README.md) · 本仓 [`B-PIPE-MATERIAL-KTX-SEMANTICS-SOURCES-20261113`](../../docs/collaboration/local-jobs/B-PIPE-MATERIAL-KTX-SEMANTICS-SOURCES-20261113.md)（2026-12-08 核实）。

### 湿地压缩后看似无损，为什么局部高光消失？

**先测材质的重要区域，而非全图 PSNR。** 对泵站实际消费的八张 1K / 1536×2048 散图，以 Khronos KTX 4.4.2（稳定版本）编码两份：ETC1S `--qlevel 255` 与 UASTC `--uastc-quality 2 --zstd 8`（未开 RDO），均生成 box mip，平铺图 wrap、世界坐标图 clamp。对照为同一输入的未压缩 RGBA8、同样的 mip 配方。16 份均通过 KTX validate，直接调用该客户端 Three r186 随附的 WASM 转码器解出所有级别的 BC7、ETC RGB 与 RGBA32；下面是实际 BC7 块经 CPU 解码回像素的测量，并非仅由码率推断误差。

| 核心误差（L0 / L3 / L5） | ETC1S → BC7 | UASTC → BC7 | 建议 |
|---|---:|---:|---|
| 湿区清漆强度 R 绝对误差 P95（8 位） | 59 / 158 / 187.75 | 2 / 6 / 8 | 保留原 PNG，勿先压缩 |
| 粗糙度 ORM G 全图绝对误差 P95（8 位） | 5 / 11 / 11 | 0 / 1 / 3 | 保留原 PNG |
| 地坪微观法线角误差 P95 | 3.51° / 1.27° / 0° | 1.00° / 0.45° / 0° | UASTC 首选候选 |
| 世界接缝法线，接缝有效像素角误差 P95（L0） | 3.80° | 0.63° | UASTC 第二候选 |

湿区取每一级未压缩参考的清漆强度 R ≥ 0.5（不是运行时的二值判定，实际着色连续）；仅看 ETC1S **全图** L0 P95 会得到 3/255，看不出这片湿地的 59/255。接缝有效像素按参考法线与 +Z 的夹角 > 4° 选取；角比较先将 RGB 映射到 [-1,1] 并单位化。L5 的误差来自低分辨率实际解码，不是放大顶层图。相同 mip 配方是为隔离编码影响，仍不能当成已验证了运行时材质高光或抗闪烁。

**有选择地花带宽省纹理常驻量。** 两张法线由原 PNG 共 1,422,459 B 变成 UASTC 共 1,567,910 B，多传 145,451 B，但全部 mip 从 RGBA32 的 22,369,616 B 变为实际转码 BC7 块的 5,592,480 B（约少 16 MiB）。若落到 RGBA32 兜底就没有这项收益；ETC/ASTC 等目标仍应另测质量。当前 JPG 颜色两张不必换，线性宏观颜色乘子、清漆、ORM 和金属粗糙度仍留原图：高质量 UASTC 大多比源图更大，而 ETC1S 会掩盖接缝和局部湿润差异。

**实际接入陷阱**：`CompressedTexture.flipY` 与原 `TextureLoader` 上传普通图的语义不同，不支持对压缩块靠设置属性翻转。该场景六张地坪图原本靠 `flipY=true`，离线预翻转行后才编码，另两张设施表面原本不翻转；切换后压缩贴图保持 `flipY=false`，不可错翻法线绿通道或世界遮罩。由 `KTX2Loader.detectSupport(renderer)` 使用设备实际能力决定格式，并遵守原纹理的 UV 通道、wrap、色彩空间与生命周期；只有固有色用 sRGB，线性颜色乘子不能按名字当普通照片处理。`generateMipmaps` 对压缩结果保持 false，使用完整已编码 mip。RGBA32 与 BC7 的数值是纯转码缓冲区字节数，不是 WebGL 显存计量或帧率测量。

来源（2026-12-27）：[KTX 4.4.2 官方发布](https://github.com/KhronosGroup/KTX-Software/releases/tag/v4.4.2) · [ktx create 参数](https://github.khronos.org/KTX-Software/ktxtools/ktx_create.html) · [Three KTX2Loader](https://threejs.org/docs/pages/KTX2Loader.html) · [CompressedTexture](https://threejs.org/docs/pages/CompressedTexture.html)。图像、着色器与实测编码保存在项目私有交付，不在知识库重新分发。当前建议只试两张法线的小范围 A/B，无需改变已交付的完整场景。

### 地面近看没问题，远处高光还会不会闪？

**先保留原材质，沿同一路径由近走远并横移，看掠射角的高光；只有出现问题才试法线与粗糙度的配对 mip。** 普通缩图分别平均两张图。一个像素覆盖多颗朝向不同的骨料时，平均法线趋平，但粗糙度图不知道刚丢掉了多少朝向差异。配对过滤把这部分差异计入低分辨率层的粗糙度，保留近景原值。它不修 UV 接缝、几何边缘或法线方向错误。

- **Godot 4.8 实测**：取 Concrete Floor 01 官方 1K PNG 的 `arm` 与 `nor_gl`，ARM 无损导入并生成 mip。对照组关闭粗糙度过滤；实验组在 ARM 的 Roughness 选 **Green**，Source Normal 指向同 UV 的法线。无头导入后解码两份 `.ctex`：1024² 顶层完全相同；64² 的第 4 级中，G 通道均值由 134.47 升至 136.09（8 位），R/B 不变。把法线换成平面，各级都没有变化；误选 Red 则只改了 AO，粗糙度完全没动。
- **离线交给 Web 管线时先拆通道。** Filament 的 `roughness-prefilter --roughness-map` 读取输入的第一个通道，要求法线和粗糙度同尺寸、正方形且边长为二的幂。对打包 ORM 应先抽 G；将输出按级写回 G，保留对应层的 R/B，确认交付格式和加载器保留这些级别，而非从顶层重生。若材质另外放大法线强度，可将切线法线解码为 `n`，以 `normalize(vec3(n.xy * scale, n.z))` 重编码供离线比较。上述公开贴图取 2.75 倍时，同一 Godot 导入器得到第 4 级 G 均值 144.77；用原法线预滤并不代表匹配这个强度。

这些数值是导入结果，不是闪烁评分。FPS 地坪当前 A/B 保留相同法线强度与原采样方式；待实机固定光照、曝光、镜头路径和画质比较，分别看砖缝是否连贯与高光是否跳动，再决定是否另做预滤。未验证 Three.js 实际采样，也未实跑 Filament CLI。

依据（2026-12-27）：[Concrete Floor 01（Rob Tuytel，CC0）](https://polyhaven.com/a/concrete_floor_01) · [Godot 导入操作和作用范围](https://docs.godotengine.org/en/stable/tutorials/3d/3d_antialiasing.html#texture-roughness-limiter-on-import) · [Godot 4.8 配对 mip 实现](https://github.com/godotengine/godot/blob/6b1d9928d/core/io/image.cpp#L2185-L2339) · [Filament 输入及通道要求](https://github.com/google/filament/blob/e617d5e7de692885c60b940c521f4a9c4eb25e39/tools/roughness-prefilter/src/main.cpp#L287-L341)。

<a id="auto-quality-hysteresis"></a>

## 11. 滑动窗口 P95 滞回自动画质控制器（防档位闪烁）

**✅ 自动画质（Auto Quality）必须基于原始前台 `rAF` 帧间隔的最近秩 P95 与非对称滞回死区（Hysteresis Deadband），严禁用单阈值平均 FPS 触发升降档。** 在 [`Star-Rush-Reborn` 自动画质复核](../../docs/collaboration/local-jobs/B-STAR-AUTO-PACING-20261120.md)中，朴素自动画质暴露出三类高频工程故障：① **乒乓闪烁**：高档 `24 ms` 降到中档变 `15.5 ms`，下一秒立刻升回高档再次卡顿，循环切换引发渲染目标重建闪烁（候选引入滞回与退避后，持续同负载下的失败升档从 `6` 次压至 `1` 次）；② **生命周期污染**：倒计时、结算弹窗或后台切回首帧混入采样窗，导致冷首局与热重开初始档位不一致；③ **像素预算倒挂**：高档锁 `DPR=1` 而低档漏限 `devicePixelRatio` 画出更多像素。

以下零依赖 TypeScript 实现可直接接入 Web3D 主循环，内置像素单调性校验、非对称升降档窗口、乒乓失败指数退避与生命周期清窗契约：

```ts
export type QualityTierId = 'high' | 'medium' | 'low';

export interface QualityTierSpec {
  id: QualityTierId;
  renderScale: number; // 强制单调递减：低档绝不能比高档画更多像素
  shadowMapSize: number;
  enableHalfResAO: boolean;
  enableBloom: boolean;
}

export const DEFAULT_QUALITY_TIERS: readonly QualityTierSpec[] = [
  { id: 'high', renderScale: 1.0, shadowMapSize: 2048, enableHalfResAO: true, enableBloom: true },
  { id: 'medium', renderScale: 0.85, shadowMapSize: 1024, enableHalfResAO: false, enableBloom: true },
  { id: 'low', renderScale: 0.67, shadowMapSize: 0, enableHalfResAO: false, enableBloom: false },
];

export class AutoQualityGovernor {
  private tierIndex = 0;
  private samples: number[] = [];
  private slowStreak = 0;
  private fastStreak = 0;
  private lastSwitchWallMs = -Infinity;
  private failedUpgradeCount = 0;
  private upgradedFromIndex: number | null = null;

  constructor(
    private readonly tiers: readonly QualityTierSpec[] = DEFAULT_QUALITY_TIERS,
    private readonly cfg = {
      windowFrames: 90,          // 约 1.5 s 前台窗口
      downgradeP95Ms: 22.0,      // P95 > 22.0 ms 连续 2 窗快速降档止损
      upgradeP95Ms: 14.2,        // P95 < 14.2 ms 连续 5 窗才谨慎升档（60 Hz 锁帧 ~16.7 ms 稳留死区不乱跳）
      downgradeWindows: 2,
      upgradeWindows: 5,
      baseCooldownMs: 4000,
    }
  ) {
    for (let i = 1; i < tiers.length; i++) {
      if (tiers[i]!.renderScale > tiers[i - 1]!.renderScale) {
        throw new Error(`Invalid tier budget: ${tiers[i]!.id} renders more pixels than ${tiers[i - 1]!.id}`);
      }
    }
  }

  get currentTier(): QualityTierSpec { return this.tiers[this.tierIndex]!; }

  /** 倒计时、暂停、document.hidden 或重开对局时调用：只清采样窗，不篡改已收敛档位 */
  resetSamplingWindow(): void {
    this.samples.length = 0;
    this.slowStreak = 0;
    this.fastStreak = 0;
  }

  /** 仅在局内前台运行态（running && !document.hidden）喂入未截断的原始 rAF 间隔 */
  recordForegroundFrame(rawDeltaMs: number, wallNowMs: number): QualityTierSpec | null {
    if (!Number.isFinite(rawDeltaMs) || rawDeltaMs <= 0) return null;
    this.samples.push(rawDeltaMs); // 保留 >=1000 ms 真卡顿样本，不粉饰尾部毛刺
    if (this.samples.length < this.cfg.windowFrames) return null;

    const sorted = [...this.samples].sort((a, b) => a - b);
    const p95 = sorted[Math.min(sorted.length - 1, Math.max(0, Math.ceil(0.95 * sorted.length) - 1))]!;
    this.samples.length = 0;

    const cooldown = this.cfg.baseCooldownMs * Math.pow(2, Math.min(this.failedUpgradeCount, 3));
    if (wallNowMs - this.lastSwitchWallMs < cooldown) return null;

    if (p95 > this.cfg.downgradeP95Ms) {
      this.slowStreak++;
      this.fastStreak = 0;
      if (this.slowStreak >= this.cfg.downgradeWindows && this.tierIndex < this.tiers.length - 1) {
        if (this.upgradedFromIndex !== null) this.failedUpgradeCount++; // 升档后被打回，指数退避防闪烁
        this.tierIndex++;
        this.slowStreak = 0;
        this.lastSwitchWallMs = wallNowMs;
        return this.currentTier;
      }
      return null;
    }

    if (p95 < this.cfg.upgradeP95Ms) {
      this.fastStreak++;
      this.slowStreak = 0;
      if (this.fastStreak >= this.cfg.upgradeWindows && this.tierIndex > 0) {
        this.upgradedFromIndex = this.tierIndex;
        this.tierIndex--;
        this.fastStreak = 0;
        this.lastSwitchWallMs = wallNowMs;
        return this.currentTier;
      }
      return null;
    }

    this.slowStreak = 0;
    this.fastStreak = 0;
    return null;
  }
}
```

**注意事项**：在 60 Hz 垂直同步显示器上，即使低档 GPU 余量充足，浏览器 `requestAnimationFrame` 间隔仍稳定在 `~16.7 ms`（恰落在 `[14.2, 22.0] ms` 滞回死区内）；控制器保守停留在已降档位属于防止盲目回跳的预期行为，若需在 VSync 下探测升档余量，须结合 WebGPU `timestamp-query` 或 CPU `drawMs` 渲染提交耗时辅助判定，不能把 `16.7 ms` rAF 间隔误读为 GPU 满载。
<a id="webgpu-compute-mrt-telemetry-gate"></a>

## 12. WebGPU 计算管线、MRT 字节对齐预算与时间戳／显存遥测离线门禁

**✅ WebGPU 管线提交前必须用离线清单门禁同时核验「颜色附件字节与组件对齐成本（`maxColorAttachmentBytesPerSample <= 32`）」「WGSL 计算工作组调用与共享内存上限（`<= 256` 线程、`<= 16384 B`）」以及「`timestamp-query` 256 字节解析对齐与重载常驻显存泄漏斜率」，严禁只凭贴图存储字节估算渲染目标预算。**

如 §6 与 §11 所述，浏览器 WebGPU 生产管线存在三类高频静态与遥测陷阱：
1. **颜色附件像素字节成本与槽位对齐损耗**：按 [W3C WebGPU 规范 §26.1.1 颜色附件字节数计算](https://www.w3.org/TR/webgpu/#abstract-opdef-calculating-color-attachment-bytes-per-sample)及[素色格式表](https://www.w3.org/TR/webgpu/#plain-color-formats)，管线按附件槽位顺序递推 `total = round_up(total, renderTargetComponentAlignment) + renderTargetPixelByteCost`。其中可混合归一化格式 `rgba8unorm`／`bgra8unorm`（及 `-srgb`）因片上混合精度的验证成本高达 **`8` bytes/sample**（与 `rgba16float` 相同，而整数格式 `rgba8uint`／`rgb10a2uint` 成本为 `4` bytes），`rg11b10ufloat` 作为渲染目标成本为 `(8, 4)` 且必须显式启用 `"rg11b10ufloat-renderable"` 特性；此外，若把低对齐附件（如 `r8unorm` `(1, 1)`）排在 `rgba32float` `(16, 4)` 之前，对齐填充会额外吃掉 `3` bytes/sample，使原本可放进默认 `32` bytes/sample 的多目标延迟渲染直接触发 `createRenderPipeline` 校验失败。
2. **WGSL 计算着色器工作组上限与非一致控制流屏障**：W3C 默认兼容限制要求 `workgroup_size` 满足 `x <= 256, y <= 256, z <= 64`、`x * y * z <= 256` 且 `var<workgroup>` 共享存储总字节 `<= 16384`；任何落入线程分歧分支（Non-Uniform Control Flow）的 `workgroupBarrier()`／`storageBarrier()` 均违反 WGSL 一致性静态规则。
3. **GPU 时间戳量化噪声、计数器回绕与热重开显存泄漏**：[Chrome WebGPU 开发者特性文档](https://developer.chrome.com/docs/web-platform/webgpu/developer-features)明确说明，未开启开发者标志的常规用户浏览器会将 `timestamp-query` 结果量化至 `100 µs`（`0.1 ms`）防侧信道计时，且 `resolveQuerySet` 的 `destinationOffset` 必须按 `256` 字节对齐、单个 `GPUQuerySet` 容量 `<= 4096`；解析遥测日志时必须剔除硬件计时器偶发重置造成的 `end_ns < begin_ns` 负增量样本（异常比例 `> 5%` 直接阻断），并在连续 `>= 3` 次对局销毁重开快照中拦截未调用 `.destroy()` 的 `GPUBuffer`／`GPUTexture` 单调常驻显存增长。「未验证」：下方离线脚本仅在无 GPU CI 中静态校验 WebGPU 规范预算与遥测快照 JSON，不替代目标显卡驱动、浏览器 Dawn／wgpu 后端与真实页面帧率的实机验收。

```python
#!/usr/bin/env python3
"""audit_webgpu_pipeline_budget.py —— WebGPU MRT 对齐字节成本、WGSL 工作组上限与时间戳/显存重开泄漏离线门禁。"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

# W3C WebGPU Plain Color Formats: format -> (renderTargetPixelByteCost, renderTargetComponentAlignment)
_COLOR_FORMAT_COST_ALIGN: dict[str, tuple[int, int]] = {
    "r8unorm": (1, 1),
    "r8uint": (1, 1),
    "r8sint": (1, 1),
    "r16uint": (2, 2),
    "r16sint": (2, 2),
    "r16float": (2, 2),
    "rg8unorm": (2, 1),
    "rg8uint": (2, 1),
    "rg8sint": (2, 1),
    "r32uint": (4, 4),
    "r32sint": (4, 4),
    "r32float": (4, 4),
    "rg16uint": (4, 2),
    "rg16sint": (4, 2),
    "rg16float": (4, 2),
    "rgba8unorm": (8, 1),
    "rgba8unorm-srgb": (8, 1),
    "bgra8unorm": (8, 1),
    "bgra8unorm-srgb": (8, 1),
    "rgba8uint": (4, 1),
    "rgba8sint": (4, 1),
    "rgb10a2uint": (4, 4),
    "rgb10a2unorm": (8, 4),
    "rg11b10ufloat": (8, 4),
    "rg32uint": (8, 4),
    "rg32sint": (8, 4),
    "rg32float": (8, 4),
    "rgba16uint": (8, 2),
    "rgba16sint": (8, 2),
    "rgba16float": (8, 2),
    "rgba32uint": (16, 4),
    "rgba32sint": (16, 4),
    "rgba32float": (16, 4),
}

_DEFAULT_LIMITS: dict[str, int] = {
    "maxColorAttachments": 8,
    "maxColorAttachmentBytesPerSample": 32,
    "maxComputeWorkgroupSizeX": 256,
    "maxComputeWorkgroupSizeY": 256,
    "maxComputeWorkgroupSizeZ": 64,
    "maxComputeInvocationsPerWorkgroup": 256,
    "maxComputeWorkgroupStorageSize": 16384,
    "maxQuerySetCount": 4096,
    "queryResolveAlignment": 256,
}


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_pos_finite_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)) and float(v) > 0.0


def compute_mrt_bytes_per_sample(
    targets: list[str | None],
    enabled_features: set[str],
) -> tuple[int, list[str]]:
    errs: list[str] = []
    total = 0
    for slot, fmt in enumerate(targets):
        if fmt is None:
            continue
        if not isinstance(fmt, str) or fmt not in _COLOR_FORMAT_COST_ALIGN:
            errs.append(f"slot[{slot}] 使用未知或不可作为颜色渲染目标的格式: {fmt!r}")
            continue
        if fmt == "rg11b10ufloat" and "rg11b10ufloat-renderable" not in enabled_features:
            errs.append(f"slot[{slot}] 使用 rg11b10ufloat 渲染目标但未启用 'rg11b10ufloat-renderable' 特性")
        cost, align = _COLOR_FORMAT_COST_ALIGN[fmt]
        total = ((total + align - 1) // align) * align + cost
    return total, errs


def audit_webgpu_manifest(manifest: dict[str, object]) -> dict[str, object]:
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return {"verdict": "FAIL", "errors": ["顶层清单必须为 JSON 对象"]}

    raw_feats = manifest.get("enabled_features", [])
    if not isinstance(raw_feats, list) or not all(isinstance(x, str) for x in raw_feats):
        return {"verdict": "FAIL", "errors": ["enabled_features 必须为字符串数组"]}
    features = set(raw_feats)

    limits = dict(_DEFAULT_LIMITS)
    raw_limits = manifest.get("limits", {})
    if not isinstance(raw_limits, dict):
        return {"verdict": "FAIL", "errors": ["limits 必须为对象"]}
    for k, v in raw_limits.items():
        if k not in _DEFAULT_LIMITS or not _is_int(v) or int(v) < _DEFAULT_LIMITS[k]:
            errors.append(f"limits.{k}={v!r} 非法（仅允许已知键且不得低于 W3C WebGPU 基础下界 {_DEFAULT_LIMITS.get(k)}）")
        else:
            limits[k] = int(v)

    # 1. 渲染管线 MRT 颜色附件对齐字节成本校验
    r_passes = manifest.get("render_pipelines", [])
    mrt_summaries: list[dict[str, object]] = []
    if not isinstance(r_passes, list):
        errors.append("render_pipelines 必须为数组")
    else:
        for idx, rp in enumerate(r_passes):
            if not isinstance(rp, dict):
                errors.append(f"render_pipelines[{idx}] 必须为对象")
                continue
            name = str(rp.get("name", f"rp_{idx}"))
            targets = rp.get("color_targets", [])
            has_ds = rp.get("has_depth_stencil", False)
            if not isinstance(targets, list) or not isinstance(has_ds, bool):
                errors.append(f"{name}: color_targets 须为数组且 has_depth_stencil 须为布尔值")
                continue
            if len(targets) > limits["maxColorAttachments"]:
                errors.append(f"{name}: 颜色附件槽位数 {len(targets)} 超出上限 {limits['maxColorAttachments']}")
            if all(t is None for t in targets) and not has_ds:
                errors.append(f"{name}: 渲染管线至少需包含一个有效颜色附件或深度模板附件")
            bps, fmt_errs = compute_mrt_bytes_per_sample(targets, features)
            errors.extend(f"{name}: {e}" for e in fmt_errs)
            if bps > limits["maxColorAttachmentBytesPerSample"]:
                errors.append(
                    f"{name}: 颜色附件对齐后总成本 {bps} B/sample 超出上限 {limits['maxColorAttachmentBytesPerSample']} B/sample"
                )
            mrt_summaries.append({"name": name, "bytes_per_sample": bps})

    # 2. WGSL 计算管线工作组线程、共享内存与一致性屏障校验
    c_pipes = manifest.get("compute_pipelines", [])
    if not isinstance(c_pipes, list):
        errors.append("compute_pipelines 必须为数组")
    else:
        for idx, cp in enumerate(c_pipes):
            if not isinstance(cp, dict):
                errors.append(f"compute_pipelines[{idx}] 必须为对象")
                continue
            name = str(cp.get("name", f"cp_{idx}"))
            wg = cp.get("workgroup_size")
            smem = cp.get("workgroup_storage_bytes", 0)
            bad_bar = cp.get("has_non_uniform_workgroup_barrier", False)
            if (
                not isinstance(wg, list)
                or len(wg) != 3
                or not all(_is_int(d) and int(d) >= 1 for d in wg)
                or not _is_int(smem)
                or int(smem) < 0
                or not isinstance(bad_bar, bool)
            ):
                errors.append(f"{name}: workgroup_size/workgroup_storage_bytes/has_non_uniform_workgroup_barrier 字段类型非法")
                continue
            wx, wy, wz = int(wg[0]), int(wg[1]), int(wg[2])
            inv = wx * wy * wz
            if (
                wx > limits["maxComputeWorkgroupSizeX"]
                or wy > limits["maxComputeWorkgroupSizeY"]
                or wz > limits["maxComputeWorkgroupSizeZ"]
            ):
                errors.append(f"{name}: workgroup_size=({wx},{wy},{wz}) 单维超出设备上限")
            if inv > limits["maxComputeInvocationsPerWorkgroup"]:
                errors.append(f"{name}: 工作组总调用数 {inv} 超出上限 {limits['maxComputeInvocationsPerWorkgroup']}")
            if int(smem) > limits["maxComputeWorkgroupStorageSize"]:
                errors.append(f"{name}: workgroup 共享存储 {smem} B 超出上限 {limits['maxComputeWorkgroupStorageSize']} B")
            if bad_bar:
                errors.append(f"{name}: 存在非一致控制流内的 workgroupBarrier/storageBarrier（违反 WGSL 一致性规则）")

    # 3. timestamp-query 对齐/回绕过滤与重开常驻显存泄漏斜率校验
    ts_cfg = manifest.get("timestamp_telemetry")
    p95_gpu_ms: float | None = None
    if ts_cfg is not None:
        if not isinstance(ts_cfg, dict):
            errors.append("timestamp_telemetry 必须为对象")
        else:
            if "timestamp-query" not in features:
                errors.append("启用 timestamp_telemetry 时 enabled_features 必须声明 'timestamp-query'")
            q_cnt = ts_cfg.get("query_count")
            r_off = ts_cfg.get("resolve_offset_bytes", 0)
            budget_ms = ts_cfg.get("gpu_frame_budget_ms")
            pairs = ts_cfg.get("frame_pass_ns_pairs", [])
            if not _is_int(q_cnt) or not (2 <= int(q_cnt) <= limits["maxQuerySetCount"]):
                errors.append(f"query_count={q_cnt!r} 须为 [2, {limits['maxQuerySetCount']}] 内整数")
            if not _is_int(r_off) or int(r_off) < 0 or (int(r_off) % limits["queryResolveAlignment"]) != 0:
                errors.append(f"resolve_offset_bytes={r_off!r} 必须为 {limits['queryResolveAlignment']} 字节的非负整数倍")
            if not _is_pos_finite_num(budget_ms):
                errors.append("gpu_frame_budget_ms 须为有限正数")
            if not isinstance(pairs, list) or len(pairs) == 0:
                errors.append("frame_pass_ns_pairs 须为非空时间戳对数组")
            else:
                valid_ms: list[float] = []
                reset_drops = 0
                u64_max = (1 << 64) - 1
                for p_i, pair in enumerate(pairs):
                    if (
                        not isinstance(pair, list)
                        or len(pair) != 2
                        or not (_is_int(pair[0]) and _is_int(pair[1]))
                        or not (0 <= int(pair[0]) <= u64_max and 0 <= int(pair[1]) <= u64_max)
                    ):
                        errors.append(f"frame_pass_ns_pairs[{p_i}] 须为 uint64 整数对 [begin_ns, end_ns]")
                        continue
                    b_ns, e_ns = int(pair[0]), int(pair[1])
                    if e_ns < b_ns:
                        reset_drops += 1
                    else:
                        valid_ms.append((e_ns - b_ns) / 1_000_000.0)
                if reset_drops * 20 > len(pairs):
                    errors.append(f"GPU 时间戳回绕/负增量样本占比 {reset_drops}/{len(pairs)} > 5%")
                if not valid_ms:
                    errors.append("过滤回绕样本后无有效 GPU 帧耗时数据")
                elif _is_pos_finite_num(budget_ms):
                    valid_ms.sort()
                    idx95 = min(len(valid_ms) - 1, max(0, math.ceil(0.95 * len(valid_ms)) - 1))
                    p95_gpu_ms = round(valid_ms[idx95], 4)
                    if valid_ms[idx95] > float(budget_ms):
                        errors.append(f"GPU 渲染提交 P95={p95_gpu_ms} ms 超出帧预算 {float(budget_ms)} ms")

    vram_snaps = manifest.get("vram_reload_snapshots_mib")
    if vram_snaps is not None:
        max_drift = manifest.get("max_vram_reload_drift_mib", 4.0)
        if (
            not isinstance(vram_snaps, list)
            or len(vram_snaps) < 3
            or not all(_is_pos_finite_num(x) for x in vram_snaps)
            or not _is_pos_finite_num(max_drift)
        ):
            errors.append("vram_reload_snapshots_mib 须包含 >=3 个正有限数值快照，且 max_vram_reload_drift_mib > 0")
        else:
            vals = [float(x) for x in vram_snaps]
            net_growth = vals[-1] - vals[0]
            strictly_creeping = all((vals[i] - vals[i - 1]) > 0.5 for i in range(1, len(vals)))
            if net_growth > float(max_drift) or strictly_creeping:
                errors.append(
                    f"连续重开后常驻显存疑似泄漏: 快照 {vals} MiB (净增长 {net_growth:.2f} MiB, 阈值 {float(max_drift):.2f} MiB)"
                )

    return {
        "verdict": "FAIL" if errors else "PASS",
        "mrt_pipelines": mrt_summaries,
        "p95_gpu_ms": p95_gpu_ms,
        "errors": errors,
    }


def _run_selftest() -> None:
    good = {
        "enabled_features": ["timestamp-query", "rg11b10ufloat-renderable"],
        "render_pipelines": [
            {
                "name": "gbuffer_optimal_order",
                "color_targets": ["rgba32float", "rgba16float", "rg16float", "r8unorm"],  # 16 + 8 + 4 + 1 = 29 <= 32
                "has_depth_stencil": True,
            },
            {
                "name": "hdr_bloom_rg11b10",
                "color_targets": ["rg11b10ufloat"],
                "has_depth_stencil": False,
            },
        ],
        "compute_pipelines": [
            {"name": "cull_tiles", "workgroup_size": [8, 8, 1], "workgroup_storage_bytes": 4096}
        ],
        "timestamp_telemetry": {
            "query_count": 64,
            "resolve_offset_bytes": 512,
            "gpu_frame_budget_ms": 11.5,
            "frame_pass_ns_pairs": [[1000, 9_400_000]] * 39 + [[5_000_000, 4_000_000]],
        },
        "vram_reload_snapshots_mib": [212.0, 213.1, 212.8, 213.0],
    }
    res_good = audit_webgpu_manifest(good)
    assert res_good["verdict"] == "PASS", f"Expected PASS, got {res_good}"

    bad_rgba8 = dict(good, render_pipelines=[{"name": "mrt5", "color_targets": ["rgba16float"] * 4 + ["rgba8unorm"]}])
    assert audit_webgpu_manifest(bad_rgba8)["verdict"] == "FAIL"

    bad_align = dict(
        good,
        render_pipelines=[
            {"name": "misaligned_mrt", "color_targets": ["r8unorm", "rgba32float", "r8unorm", "rgba16float", "rg16float"]}
        ],
    )
    rep_align = audit_webgpu_manifest(bad_align)
    assert rep_align["verdict"] == "FAIL" and rep_align["mrt_pipelines"][0]["bytes_per_sample"] == 34

    bad_feat = dict(
        good,
        enabled_features=["timestamp-query"],
        timestamp_telemetry=dict(good["timestamp_telemetry"], resolve_offset_bytes=128),
    )
    assert len(audit_webgpu_manifest(bad_feat)["errors"]) >= 2

    bad_vram = dict(good, vram_reload_snapshots_mib=[210.0, 210.8, 211.7, 212.6])
    assert audit_webgpu_manifest(bad_vram)["verdict"] == "FAIL"


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        _run_selftest()
        print(json.dumps({"selftest": "PASS"}))
        sys.exit(0)
    if len(sys.argv) != 2:
        print("Usage: python3 audit_webgpu_pipeline_budget.py <manifest.json | --selftest>", file=sys.stderr)
        sys.exit(2)
    report = audit_webgpu_manifest(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["verdict"] == "PASS" else 1)
```

依据：[W3C WebGPU 颜色附件字节成本算法](https://www.w3.org/TR/webgpu/#abstract-opdef-calculating-color-attachment-bytes-per-sample) · [W3C WebGPU 默认限制表](https://www.w3.org/TR/webgpu/#limits) · [Chrome WebGPU 时间戳量化与开发者特性](https://developer.chrome.com/docs/web-platform/webgpu/developer-features)（2026-12-09 核实）。

<a id="anti-toy-blind-eval-and-render-gate"></a>

## 13. 「反玩具（Anti-Toy）」≤ 4.0/10 盲评强否决标准与 3A 渲染基线离线门禁

**✅ 独立视觉盲评必须执行「非补偿式一票封顶（Non-Compensatory Veto）」：凡命中以下六类玩具级视觉或伪 PBR 接线红线之一，无论单元测试覆盖率或 FPS 多高，最终盲评得分强制封顶 `≤ 4.0 / 10` 并判 `FAIL`；命中七大支柱非玩具类配置缺口则封顶 `≤ 6.5 / 10` 判 `FAIL`。** AI Agent 在无严格否决项的加权打分制下，极易靠「100 FPS＋阴影开启＋文字排版工整」把球体树、纯色平地和浏览器默认 `<select>` 下拉框打到 `7.5–8.5` 虚假高分；下表将主观审美固化为不可伪造的几何／材质／DOM／像素判据：

| 红线编号 | 强否决项（命中任意一条强制 `≤ 4.0 / 10 FAIL`） | 视觉盲评直觉特征（截图可辨） | 离线清单／DOM／像素确定性拦截口径 |
|---|---|---|---|
| **`AT-01`** | **原始基础几何冒充具象资产** | 树木是绿球／二十面体插圆柱，角色／敌人是胶囊或方块拼人，车辆／枪械是无倒角积木 | 可见具象语义节点（`tree`/`foliage`/`character`/`hero`/`enemy`/`vehicle`/`weapon`/`rock`，排除 `visible=false` 的 `UCX_` 碰撞代理壳）使用 `Sphere`/`Icosahedron`/`Capsule`/`Box`/`Cone`/`Cylinder` 等原始几何 |
| **`AT-02`** | **无纹理纯色平面／漏绑 `uv1` 假 PBR** | 路面、草地、兵线或建筑立面呈平滑塑料纯色，接缝与凹槽无微粗糙度与腔体暗部 | 可见主表面（`terrain`/`road`/`track`/`lane`/`wall`/`building`）缺 `baseColorTexture`、线性 `normalTexture` 或 `ORM`/粗糙度图；或启用 `aoMap` 却漏绑 `uv1` 顶点属性 |
| **`AT-03`** | **带缝／拉伸／烤死阴影或有损法线** | 地面重复十字格纹刺眼、墙面贴图横向拉丝模糊、反照率自带死黑斜影，或高光呈方块马赛克 | `uv_stretch_ratio > 2.5`、平铺跨边 `seam_rmse > 1.5`；或法线图误用有损 `VP8` WebP／`ETC1S`／`sRGB`／双通道 `--normal_mode` 致偏离单位模长纹素占比 `bad_unit_normal_ratio > 0.02` |
| **`AT-04`** | **8 位 LDR 死灰环境光或未标定抬灰** | 金属与清漆无高光火花、天顶星状极点撕裂或 `±180°` 竖缝，或整幅画面像蒙了一层灰白雾纱 | 拿 8 位 PNG/JPG（`peak_linear_y <= 1.05`）直喂 `PMREMGenerator`、下半球 `P10 > 0.25`；或实机 8 位 `sRGB` 截图暗部 `P5 > 32`、明暗跨度 `P95 - P5 < 95`（注意区分本节 8 位 `sRGB [0,255]` 像素分位与 [Nano Banana `target-look`](assets/nano-banana-3a-pipeline.md) 的 `[0,1]` 线性辐射亮度标尺） |
| **`AT-05`** | **浏览器原生 HTML 表单冒充局内 HUD** | 战斗或驾驶主视口悬浮灰白系统默认 `<select>` 下拉框、原生 `<input>` 滑块或未样式化系统按钮 | 活跃游玩态下存在可见原生 `<select>`/`<input>`/`<textarea>` 或 `appearance: auto` 按钮（含 `<details>` 折叠抽屉被作者 CSS `display: flex` 击穿 `:not([open])` 致子 `<select>` 宽度 `> 0` 的隐性泄漏） |
| **`AT-06`** | **伪 3A 管线空转与 Draw-Call 失控** | 边缘高光狗牙飞白、太阳直射面被屏幕 AO 染成黑灰煤圈、局部粉紫 `#FF00FF` 或死黑方块／透明底漏出 | 错写 `undefined` 色调映射（如 `PBRNeutralToneMapping`）、`FXAA` 跑在 `renderOutput` 之前、屏幕 AO 直乘最终受光色、`>= 8` 件同构重复网格未走 `InstancedMesh`/`BatchedMesh`、Draw Calls 超预算，或截图检出洋红／`8×8` 死黑块／透明画布漏底 |

### 可直接注入 `universal_blind_eval` 的反玩具强否决评分卡（`AAA-Web3D-Blind-Rubric-v2`）

```text
[AAA-Web3D-Blind-Rubric-v2 · 非补偿式强否决规则]
你正在以 2026 商业级 WebGPU / Three.js Physical PBR 标准独立盲评实机 100% 原分辨率截图与渲染清单。
第一步（一票封顶预审，先于任何加权打分）：逐项核查是否存在以下 6 类「玩具级自嗨」缺陷：
  AT-01 球体/二十面体/胶囊/积木方块直接充当树木、植被、岩石、载具、武器或角色；
  AT-02 地表/赛道/兵线/建筑主体为无纹理纯色平面，或缺少法线/粗糙度微表面受光细节；
  AT-03 明显十字平铺接缝、UV 严重拉伸贴纸墙、烤死定向黑影或块状崩坏的法线高光；
  AT-04 8 位 LDR 死灰环境反射、天空极点捏合/接缝，或暗部黑电平抬灰发雾（无深暗接触阴影）；
  AT-05 活跃战斗/驾驶画面暴露浏览器原生 <select>/<input>/<textarea> 或默认系统表单按钮充当 HUD；
  AT-06 错写色调映射常量、FXAA 未经色调映射锯齿、太阳直射面被 AO 抹黑、重复网格未实例化致 Draw-Call 超预算，或 #FF00FF 洋红／NaN 死黑块／透明画布漏底。
裁决铁律：只要命中 AT-01..AT-06 任意一条，最终总分必须强制封顶 <= 4.0 / 10 且 verdict = "FAIL"（高帧率、零报错或玩法测试全绿均不得抵消画面否决项）。仅当 6 项反玩具预审全部清零且满足七大支柱 PBR 光影层次时，才允许进入 7.0–10.0 分段评定。
```

### 零依赖 3A 渲染七大支柱与反玩具离线门禁脚本（纯 Python 3.10+ 标准库）

将下方脚本保存为 `tools/audit_aaa_web_render_gate.py`，无需安装 `numpy` 或 `Pillow`，仅凭 Python 3.10+ 标准库即可同时审计 **渲染管线／场景图／HUD DOM 清单 JSON** 与 **实机 8 位 RGB/RGBA PNG 截图**（严格校验 PNG 签名、Chunk CRC-32、防压缩炸弹解压上限与五种 RFC 2083 扫描线滤波器）。内置 `--selftest` 兼容常规模式与 `python3 -O` 优化模式。**适用边界与「未验证」声明**：本脚本在离线与无头 CI 阶段确定性拦截 `AT-01..AT-06` 几何／贴图契约／DOM 泄漏／静态像素分位事故；跨帧时域稳定性（TRAA 鬼影、CSM 级联切换闪烁、SSR 俯仰扫线截断）及目标硬件浏览器真实 WebGPU 帧率不在单帧离线门禁证明范围内，交付前仍须结合真机连续采样与独立双序盲评，未跑真机前一律标为**「未验证」**。

```python
#!/usr/bin/env python3
"""audit_aaa_web_render_gate.py —— 零依赖 3A WebGPU/Three.js 七大支柱渲染清单 + 实机 PNG 反玩具 (<=4.0 FAIL) 门禁。"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import struct
import sys
import zlib

_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_PRIMITIVE_GEOMS = frozenset({
    "spheregeometry", "icosahedrongeometry", "dodecahedrongeometry",
    "octahedrongeometry", "tetrahedrongeometry", "capsulegeometry",
    "boxgeometry", "conegeometry", "cylindergeometry", "torusgeometry",
})
_REPRESENTATIONAL_ROLES = frozenset({
    "tree", "foliage", "pine", "bush", "canopy", "character", "hero",
    "minion", "enemy", "npc", "vehicle", "car", "weapon", "gun", "rifle", "rock", "boulder",
})
_PRIMARY_SURFACE_ROLES = frozenset({
    "terrain", "ground", "road", "track", "asphalt", "lane", "wall", "building", "facade", "structure",
})
_VALID_TONE_MAPPINGS = frozenset({"ACESFilmicToneMapping", "NeutralToneMapping", "AgXToneMapping"})
_BATCH_MODES = frozenset({"InstancedMesh", "BatchedMesh", "gpu_compute_instanced"})


def _is_strict_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_finite_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _load_strict_json(raw: str) -> object:
    def _no_dups(pairs: list[tuple[str, object]]) -> dict[str, object]:
        out: dict[str, object] = {}
        for k, val in pairs:
            if k in out:
                raise ValueError(f"JSON 存在重复键: {k!r}")
            out[k] = val
        return out

    return json.loads(
        raw,
        object_pairs_hook=_no_dups,
        parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"非法非标准 JSON 常量: {c}")),
    )


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png_rgba8(data: bytes) -> tuple[int, int, int, bytes]:
    """严格解码 8-bit 非隔行 RGB(2)/RGBA(6) PNG，返回 (width, height, channels, raw_pixels)。"""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 33 or data[:8] != _PNG_SIG:
        raise ValueError("无效 PNG 文件头")
    pos = 8
    n = len(data)
    width = height = color_type = -1
    idat_parts: list[bytes] = []
    seen_ihdr = False
    seen_iend = False

    while pos < n:
        if pos + 8 > n:
            raise ValueError("PNG chunk 头部截断")
        length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        pos += 8
        if pos + length + 4 > n:
            raise ValueError(f"PNG chunk {ctype!r} 数据截断")
        payload = data[pos : pos + length]
        expected_crc = struct.unpack(">I", data[pos + length : pos + length + 4])[0]
        pos += length + 4
        actual_crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise ValueError(f"PNG chunk {ctype.decode('latin1', 'replace')} CRC32 校验失败")

        if not seen_ihdr:
            if ctype != b"IHDR" or length != 13:
                raise ValueError("PNG 首块必须为 13 字节 IHDR")
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", payload)
            if not (1 <= width <= 8192 and 1 <= height <= 8192):
                raise ValueError(f"PNG 尺寸越界: {width}x{height}")
            if bit_depth != 8 or color_type not in (2, 6) or comp != 0 or filt != 0 or interlace != 0:
                raise ValueError(
                    f"仅支持 8-bit 非隔行 RGB/RGBA PNG (got depth={bit_depth}, color_type={color_type}, interlace={interlace})"
                )
            seen_ihdr = True
        elif ctype == b"IHDR":
            raise ValueError("PNG 出现重复 IHDR")
        elif ctype == b"IDAT":
            idat_parts.append(payload)
        elif ctype == b"IEND":
            seen_iend = True
            break

    if not seen_ihdr or not seen_iend or not idat_parts:
        raise ValueError("PNG 缺少有效 IDAT 或 IEND 块")

    channels = 3 if color_type == 2 else 4
    stride = width * channels
    expected_raw = height * (1 + stride)
    compressed_idat = b"".join(idat_parts)
    try:
        decomp = zlib.decompressobj()
        chunks: list[bytes] = []
        out_len = 0
        buf = compressed_idat
        while buf:
            piece = decomp.decompress(buf, (expected_raw + 1) - out_len)
            chunks.append(piece)
            out_len += len(piece)
            if out_len > expected_raw:
                raise ValueError(f"PNG 解压超出预期像素上限 {expected_raw} B（疑似压缩炸弹）")
            buf = decomp.unconsumed_tail
            if not piece and buf:
                raise ValueError("PNG zlib 流停滞且未达 EOF")
        raw = b"".join(chunks)
    except zlib.error as exc:
        raise ValueError(f"PNG IDAT zlib 解压失败: {exc}") from exc
    if len(raw) != expected_raw or not decomp.eof or decomp.unconsumed_tail or decomp.unused_data:
        raise ValueError(
            f"PNG 解压流长度或尾标异常: expected={expected_raw}, got={len(raw)}, eof={decomp.eof}, unused={len(decomp.unused_data)}"
        )

    out = bytearray(height * stride)
    prev = bytearray(stride)
    src_off = 0
    dst_off = 0
    for _ in range(height):
        ftype = raw[src_off]
        src_off += 1
        cur = bytearray(raw[src_off : src_off + stride])
        src_off += stride
        if ftype == 0:
            pass
        elif ftype == 1:
            for i in range(channels, stride):
                cur[i] = (cur[i] + cur[i - channels]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                cur[i] = (cur[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = cur[i - channels] if i >= channels else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = cur[i - channels] if i >= channels else 0
                up = prev[i]
                up_left = prev[i - channels] if i >= channels else 0
                cur[i] = (cur[i] + _paeth(left, up, up_left)) & 0xFF
        else:
            raise ValueError(f"未知 PNG 扫描线滤波器类型: {ftype}")
        out[dst_off : dst_off + stride] = cur
        prev = cur
        dst_off += stride

    return width, height, channels, bytes(out)


def _percentile_sorted(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = (q / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def analyze_png_bytes(png_bytes: bytes, block: int = 8) -> dict[str, float | int]:
    w, h, ch, pix = decode_png_rgba8(png_bytes)
    total = w * h
    lums: list[float] = [0.0] * total
    magenta_cnt = 0
    overexp_cnt = 0
    trans_cnt = 0
    sum_l = 0.0
    sum_l2 = 0.0

    idx = 0
    for p in range(total):
        r = pix[idx]
        g = pix[idx + 1]
        b = pix[idx + 2]
        a = pix[idx + 3] if ch == 4 else 255
        idx += ch
        if a < 250:
            trans_cnt += 1
        if r > 240 and g < 20 and b > 240:
            magenta_cnt += 1
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        lums[p] = lum
        sum_l += lum
        sum_l2 += lum * lum
        if lum > 250.0:
            overexp_cnt += 1

    bh, bw = h // block, w // block
    dead_blocks = 0
    total_blocks = bh * bw
    if total_blocks > 0:
        row_stride = w * ch
        for by in range(bh):
            for bx in range(bw):
                all_zero = True
                base_y = by * block
                base_x = bx * block
                for dy in range(block):
                    off = (base_y + dy) * row_stride + base_x * ch
                    for _ in range(block):
                        if pix[off] != 0 or pix[off + 1] != 0 or pix[off + 2] != 0:
                            all_zero = False
                            break
                        off += ch
                    if not all_zero:
                        break
                if all_zero:
                    dead_blocks += 1

    sorted_l = sorted(lums)
    p5 = _percentile_sorted(sorted_l, 5.0)
    p50 = _percentile_sorted(sorted_l, 50.0)
    p95 = _percentile_sorted(sorted_l, 95.0)
    mean_l = sum_l / total
    var_l = max(0.0, (sum_l2 / total) - (mean_l * mean_l))
    return {
        "width": w,
        "height": h,
        "srgb_p5": round(p5, 2),
        "srgb_p50": round(p50, 2),
        "srgb_p95": round(p95, 2),
        "srgb_span_p95_p5": round(p95 - p5, 2),
        "srgb_rms": round(math.sqrt(var_l), 2),
        "magenta_pct": round((magenta_cnt / total) * 100.0, 4),
        "dead_black_block_pct": round((dead_blocks / total_blocks) * 100.0, 3) if total_blocks else 0.0,
        "overexposed_pct": round((overexp_cnt / total) * 100.0, 2),
        "transparent_canvas_pct": round((trans_cnt / total) * 100.0, 3),
    }


def _role_tokens(role: str) -> set[str]:
    return {tok for tok in re.split(r"[^a-z0-9]+", role.lower()) if tok}


def _cosine_similarity(v1: object, v2: object) -> float | None:
    if not (isinstance(v1, list) and isinstance(v2, list) and len(v1) == 3 and len(v2) == 3):
        return None
    if not (all(_is_finite_num(x) for x in v1) and all(_is_finite_num(x) for x in v2)):
        return None
    ax, ay, az = float(v1[0]), float(v1[1]), float(v1[2])
    bx, by, bz = float(v2[0]), float(v2[1]), float(v2[2])
    na = math.sqrt(ax * ax + ay * ay + az * az)
    nb = math.sqrt(bx * bx + by * by + bz * bz)
    if na < 1e-8 or nb < 1e-8:
        return None
    return (ax * bx + ay * by + az * bz) / (na * nb)


def audit_aaa_render_gate(
    manifest: object,
    png_bytes: bytes | None = None,
) -> dict[str, object]:
    anti_toy_hits: list[dict[str, str]] = []
    pillar_failures: list[str] = []

    def _hit(code: str, detail: str) -> None:
        anti_toy_hits.append({"code": code, "detail": detail})

    if not isinstance(manifest, dict):
        _hit("AT-06", "顶层渲染清单必须为 JSON 对象")
        return {
            "verdict": "FAIL",
            "max_allowed_blind_score": 4.0,
            "anti_toy_hits": anti_toy_hits,
            "pillar_failures": pillar_failures,
            "frame_metrics": None,
        }

    # 1. 场景节点几何与主表面 PBR 槽位审计 (AT-01 / AT-02 / AT-03)
    nodes = manifest.get("scene_nodes", [])
    if not isinstance(nodes, list) or len(nodes) == 0:
        pillar_failures.append("scene_nodes 必须为非空数组")
    else:
        for i, node in enumerate(nodes):
            if not isinstance(node, dict):
                pillar_failures.append(f"scene_nodes[{i}] 必须为对象")
                continue
            name = str(node.get("name", f"node_{i}"))
            role = str(node.get("role", ""))
            tokens = _role_tokens(role) | _role_tokens(name)
            visible = node.get("visible", True) is not False
            is_collider = node.get("is_collision_proxy", False) is True
            if not visible or is_collider:
                continue

            gtype = str(node.get("geometry_type", "")).strip().lower()
            if (tokens & _REPRESENTATIONAL_ROLES) and gtype in _PRIMITIVE_GEOMS:
                _hit("AT-01", f"{name} ({role}): 使用原始几何 {node.get('geometry_type')} 冒充具象资产")

            if tokens & _PRIMARY_SURFACE_ROLES:
                if not (
                    node.get("has_base_color_tex") is True
                    and node.get("has_normal_tex") is True
                    and node.get("has_orm_or_roughness_tex") is True
                ):
                    _hit("AT-02", f"{name} ({role}): 主表面缺少 baseColor / normal / ORM(roughness) 完整物理贴图")
                if node.get("has_ao_map") is True and node.get("has_uv1") is not True:
                    _hit("AT-02", f"{name} ({role}): 挂载 aoMap 但漏绑 uv1 顶点属性（AO 静默失效）")

            uv_stretch = node.get("uv_stretch_ratio", 1.0)
            if not _is_finite_num(uv_stretch) or float(uv_stretch) > 2.5:
                _hit("AT-03", f"{name}: UV 拉伸比 {uv_stretch!r} 超出 2.5 上限")

    has_visible_primary = any(
        isinstance(nd, dict)
        and nd.get("visible", True) is not False
        and nd.get("is_collision_proxy", False) is not True
        and bool((_role_tokens(str(nd.get("role", ""))) | _role_tokens(str(nd.get("name", "")))) & _PRIMARY_SURFACE_ROLES)
        for nd in (nodes if isinstance(nodes, list) else [])
    )

    # 2. KTX2 / 法线模长 / 平铺接缝审计 (AT-03)
    textures = manifest.get("textures", [])
    if not isinstance(textures, list):
        pillar_failures.append("textures 必须为数组")
    elif has_visible_primary and len(textures) == 0:
        pillar_failures.append("存在可见主表面但 textures 清单为空")
    else:
        for i, tex in enumerate(textures):
            if not isinstance(tex, dict):
                pillar_failures.append(f"textures[{i}] 必须为对象")
                continue
            tname = str(tex.get("name", f"tex_{i}"))
            slot = str(tex.get("slot", "")).lower()
            enc = str(tex.get("encoding", "")).lower()
            cspace = str(tex.get("color_space", "")).lower()

            seam_rmse = tex.get("seam_rmse", 0.0)
            if _is_finite_num(seam_rmse) and float(seam_rmse) > 1.5:
                _hit("AT-03", f"{tname}: 平铺跨边接缝 seam_rmse={seam_rmse} > 1.5")

            if slot in ("normal", "normaltexture", "normalmap"):
                if enc in ("etc1s", "basis-lz", "lossy_vp8", "jpeg", "jpg"):
                    _hit("AT-03", f"{tname}: 法线贴图严禁使用有损色度/低码率编码 {enc!r}（须用 UASTC 或无损 VP8L）")
                if cspace != "linear":
                    _hit("AT-03", f"{tname}: 法线贴图色彩空间必须为 'linear'（当前 {cspace!r}）")
                if tex.get("normal_mode_2ch") is True:
                    _hit("AT-03", f"{tname}: 标准 Three.js PBR 禁用双通道 --normal_mode")
                bad_unit = tex.get("bad_unit_normal_ratio", 0.0)
                if not _is_finite_num(bad_unit) or float(bad_unit) > 0.02:
                    _hit("AT-03", f"{tname}: 偏离单位模长法线纹素占比 {bad_unit!r} > 0.02")
            elif slot in ("orm", "metallicroughness", "roughness", "occlusion"):
                if cspace != "linear":
                    _hit("AT-03", f"{tname}: 物理标量贴图 ({slot}) 色彩空间必须为 'linear'")
                if enc in ("lossy_vp8", "jpeg", "jpg"):
                    _hit("AT-03", f"{tname}: 物理标量贴图 ({slot}) 严禁使用有损光栅编码 {enc!r}")
                elif enc in ("etc1s", "basis-lz"):
                    pillar_failures.append(f"{tname}: ORM/粗糙度数据图应采用 UASTC 线性压缩而非 {enc!r}")
            elif slot in ("basecolor", "albedo", "emissive"):
                if cspace != "srgb":
                    pillar_failures.append(f"{tname}: 颜色贴图 ({slot}) 色彩空间必须为 'srgb'")
                if tex.get("has_baked_directional_shadow") is True:
                    _hit("AT-03", f"{tname}: BaseColor 烤入定向死黑阴影")

    # 3. PMREM IBL 辐射度与下半球黑电平审计 (AT-04)
    ibl = manifest.get("ibl")
    if not isinstance(ibl, dict):
        pillar_failures.append("缺少 ibl 配置对象")
    else:
        if ibl.get("source_is_hdr_float") is not True or ibl.get("pmrem_prefiltered") is not True:
            _hit("AT-04", "环境光未采用浮点 HDR 经 PMREMGenerator 预过滤（严禁 8-bit LDR 直喂 PMREM）")
        peak_y = ibl.get("peak_linear_y", 0.0)
        if not _is_finite_num(peak_y) or float(peak_y) < 4.0:
            _hit("AT-04", f"IBL 太阳/高光线性辐射峰 peak_linear_y={peak_y!r} < 4.0（高光死灰）")
        low_p10 = ibl.get("lower_hemisphere_p10", 1.0)
        if not _is_finite_num(low_p10) or float(low_p10) > 0.25:
            _hit("AT-04", f"IBL 下半球黑电平 lower_hemisphere_p10={low_p10!r} > 0.25（引发全局暗部抬灰）")
        if ibl.get("has_seam_or_pole_pinch") is True:
            _hit("AT-04", "天空盒存在 +-180 度经度裂缝或天顶极点星状捏合")

    # 4. 局内原生 HTML 表单 HUD 与 <details> 抽屉击穿审计 (AT-05)
    hud = manifest.get("hud", {})
    if not isinstance(hud, dict):
        pillar_failures.append("hud 字段必须为对象")
    else:
        controls = hud.get("controls", [])
        if not isinstance(controls, list):
            pillar_failures.append("hud.controls 必须为数组")
        else:
            for c_idx, c in enumerate(controls):
                if not isinstance(c, dict):
                    pillar_failures.append(f"hud.controls[{c_idx}] 必须为对象")
                    continue
                tag = str(c.get("tag", "")).strip().lower()
                in_play = c.get("in_active_gameplay", True) is True
                vis = c.get("visible", False) is True or (
                    _is_finite_num(c.get("bbox_width", 0))
                    and _is_finite_num(c.get("bbox_height", 0))
                    and float(c.get("bbox_width", 0)) > 0.0
                    and float(c.get("bbox_height", 0)) > 0.0
                )
                if in_play and vis:
                    if tag in ("select", "input", "textarea"):
                        _hit("AT-05", f"活跃游玩视口暴露原生 HTML <{tag}> 控件 ({c.get('id', 'unnamed')})")
                    elif tag == "button" and c.get("native_unstyled") is True:
                        _hit("AT-05", f"活跃游玩视口暴露未样式化系统默认 <button> ({c.get('id', 'unnamed')})")

        css_text = str(hud.get("css_snippet", ""))
        html_text = str(hud.get("html_snippet", ""))
        if html_text:
            if "<details" in html_text.lower() and re.search(r"<(select|input|textarea)\b", html_text, re.I):
                has_flex_body = bool(re.search(r"display\s*:\s*(?:inline-)?(?:flex|grid|block)", css_text, re.I))
                has_closed_guard = bool(
                    re.search(r":not\(\s*\[open\]\s*\)[^{]*\{[^}]*display\s*:\s*none", css_text, re.I)
                )
                if has_flex_body and not has_closed_guard:
                    _hit("AT-05", "<details> 折叠抽屉子容器设置 display:flex/grid 但缺少 :not([open]){display:none} 隐藏守卫")
            stripped_details = re.sub(r"<details\b[\s\S]*?</details>", "", html_text, flags=re.I)
            if re.search(r"<(select|textarea)\b(?![^>]*\bhidden\b)", stripped_details, re.I) or re.search(
                r"<input\b(?![^>]*\btype\s*=\s*['\"]hidden['\"])(?![^>]*\bhidden\b)", stripped_details, re.I
            ):
                _hit("AT-05", "HUD HTML 片段在折叠抽屉外直接暴露原生 <select>/<input>/<textarea> 表单控件")

    # 5. 七大支柱渲染管线、阴影、大气与合批预算审计 (AT-06 & Pillar Gates)
    pipe = manifest.get("pipeline")
    if not isinstance(pipe, dict):
        pillar_failures.append("缺少 pipeline 配置对象")
    else:
        tm = pipe.get("tone_mapping")
        if tm not in _VALID_TONE_MAPPINGS:
            _hit("AT-06", f"非法或幻觉色调映射常量 tone_mapping={tm!r}（严禁 PBRNeutralToneMapping/NoToneMapping）")
        elif tm == "AgXToneMapping":
            hemi = pipe.get("hemisphere_intensity", 0.0)
            env_i = pipe.get("env_intensity", 0.0)
            if (_is_finite_num(hemi) and float(hemi) > 0.35) or (_is_finite_num(env_i) and float(env_i) > 0.65):
                _hit("AT-04", f"AgXToneMapping 搭配过高底光 (hemisphere={hemi}, env={env_i}) 触发 P5 暗部抬灰")

        if pipe.get("aa_mode") == "fxaa":
            if not (pipe.get("output_color_transform") is False and pipe.get("fxaa_after_render_output") is True):
                _hit("AT-06", "FXAA 未在 outputColorTransform=false + renderOutput() 之后的 sRGB 显示域执行")

        if pipe.get("gtao_enabled") is True:
            if pipe.get("gtao_applied_to") == "final_lit_color":
                _hit("AT-06", "GTAO 直接乘在最终已受光颜色上抹黑直射高光（须经 builtinAOContext 仅作用于间接光）")
            elif pipe.get("gtao_applied_to") != "indirect_builtin_ao_context":
                pillar_failures.append("开启 GTAO 时 gtao_applied_to 须为 'indirect_builtin_ao_context'")
            if pipe.get("gtao_denoise_in_rtt") is False:
                pillar_failures.append("DenoiseNode 未经 rtt() 离屏物化，将在主通道过绘制片元内重复执行 17-tap 采样")

        sh_type = pipe.get("shadow_map_type")
        if sh_type == "PCFSoftShadowMap":
            pillar_failures.append("PCFSoftShadowMap 自 Three.js r186 已弃用，请改用内置 20-tap Vogel 软阴影的 PCFShadowMap")
        elif sh_type not in ("PCFShadowMap", "VSMShadowMap"):
            pillar_failures.append(f"未启用软阴影过滤 shadow_map_type={sh_type!r}")

        extent = pipe.get("arena_extent_m", 0.0)
        if _is_finite_num(extent) and float(extent) > 45.0 and pipe.get("csm_enabled") is not True:
            pillar_failures.append(f"场景尺度 arena_extent_m={extent} > 45m 但未挂载 CSMShadowNode/CSM 级联阴影")

        if pipe.get("bloom_enabled") is True:
            b_src = pipe.get("bloom_source")
            b_thr = pipe.get("bloom_threshold", 0.0)
            if b_src != "emissive_mrt" and (not _is_finite_num(b_thr) or float(b_thr) < 0.85):
                pillar_failures.append(f"全屏颜色泛光阈值 bloom_threshold={b_thr!r} < 0.85 且未走 emissive MRT 隔离")

        cos_sun = _cosine_similarity(pipe.get("sky_sun_direction"), pipe.get("directional_light_direction"))
        if cos_sun is None or cos_sun < 0.98:
            pillar_failures.append(f"SkyMesh 大气太阳向量与主方向光夹角余弦 {cos_sun!r} < 0.98（光影方向脱节）")

    batch = manifest.get("batching")
    if not isinstance(batch, dict):
        pillar_failures.append("缺少 batching 配置对象")
    else:
        dc = batch.get("frame_draw_calls")
        budget = batch.get("draw_call_budget", 150)
        if not (_is_strict_int(dc) and _is_strict_int(budget) and 0 < int(dc) <= int(budget) <= 150):
            _hit("AT-06", f"单帧 Draw Calls ({dc!r}) 超出桌面 3A 预算上限 ({budget!r} <= 150) 或数值非法")
        reps = batch.get("repeated_archetypes", [])
        if not isinstance(reps, list):
            pillar_failures.append("batching.repeated_archetypes 必须为数组")
        else:
            for r_idx, item in enumerate(reps):
                if not isinstance(item, dict):
                    pillar_failures.append(f"batching.repeated_archetypes[{r_idx}] 必须为对象")
                    continue
                cnt = item.get("count", 0)
                mode = item.get("mode", "")
                if not _is_strict_int(cnt) or int(cnt) < 0:
                    pillar_failures.append(f"batching.repeated_archetypes[{r_idx}].count={cnt!r} 须为非负整数")
                elif int(cnt) >= 8 and mode not in _BATCH_MODES:
                    _hit("AT-06", f"重复资产 {item.get('name', 'archetype')} 数量={cnt} >= 8 未采用 InstancedMesh/BatchedMesh")

    # 6. 实机 8-bit PNG 截图分位与坏像素门禁 (AT-04 / AT-06)
    frame_metrics: dict[str, float | int] | None = None
    if png_bytes is not None:
        try:
            frame_metrics = analyze_png_bytes(png_bytes)
        except ValueError as exc:
            _hit("AT-06", f"实机截图 PNG 解码失败: {exc}")
        else:
            max_p5 = float(manifest.get("max_srgb_p5", 32.0)) if _is_finite_num(manifest.get("max_srgb_p5", 32.0)) else 32.0
            min_span = (
                float(manifest.get("min_srgb_span", 95.0))
                if _is_finite_num(manifest.get("min_srgb_span", 95.0))
                else 95.0
            )
            if float(frame_metrics["magenta_pct"]) > 0.05:
                _hit("AT-06", f"截图检出材质丢失洋红像素 {frame_metrics['magenta_pct']}% > 0.05%")
            if float(frame_metrics["dead_black_block_pct"]) > 1.0:
                _hit("AT-06", f"截图检出 8x8 NaN/SSR 死黑块 {frame_metrics['dead_black_block_pct']}% > 1.0%")
            if float(frame_metrics["overexposed_pct"]) > 18.0:
                _hit("AT-06", f"截图检出大面积过曝死白 {frame_metrics['overexposed_pct']}% > 18.0%")
            if float(frame_metrics["transparent_canvas_pct"]) > 1.0:
                _hit("AT-06", f"截图检出 WebGPU 透明画布漏底 {frame_metrics['transparent_canvas_pct']}% > 1.0%")
            if float(frame_metrics["srgb_p5"]) > max_p5:
                _hit("AT-04", f"截图暗部黑电平抬灰 sRGB P5={frame_metrics['srgb_p5']} > {max_p5}")
            if float(frame_metrics["srgb_span_p95_p5"]) < min_span:
                _hit("AT-04", f"截图明暗动态跨度塌缩 P95-P5={frame_metrics['srgb_span_p95_p5']} < {min_span}")

    if anti_toy_hits:
        cap = 4.0
        verdict = "FAIL"
    elif pillar_failures:
        cap = 6.5
        verdict = "FAIL"
    else:
        cap = 10.0
        verdict = "PASS"

    return {
        "verdict": verdict,
        "max_allowed_blind_score": cap,
        "anti_toy_hits": anti_toy_hits,
        "pillar_failures": pillar_failures,
        "frame_metrics": frame_metrics,
    }


def _encode_test_png_rgba(w: int, h: int, pixel_fn) -> bytes:
    """生成带混合扫描线滤波器 (0..4) 的标准 8-bit RGBA PNG 供确定性自检。"""
    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
        return struct.pack(">I4s", len(payload), ctype) + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    stride = w * 4
    raw = bytearray()
    prev = bytearray(stride)
    for y in range(h):
        cur = bytearray(stride)
        for x in range(w):
            r, g, b, a = pixel_fn(x, y, w, h)
            off = x * 4
            cur[off], cur[off + 1], cur[off + 2], cur[off + 3] = r, g, b, a
        ftype = y % 5
        filt = bytearray(stride)
        for i in range(stride):
            left = cur[i - 4] if i >= 4 else 0
            up = prev[i]
            up_left = prev[i - 4] if i >= 4 else 0
            if ftype == 0:
                filt[i] = cur[i]
            elif ftype == 1:
                filt[i] = (cur[i] - left) & 0xFF
            elif ftype == 2:
                filt[i] = (cur[i] - up) & 0xFF
            elif ftype == 3:
                filt[i] = (cur[i] - ((left + up) >> 1)) & 0xFF
            else:
                filt[i] = (cur[i] - _paeth(left, up, up_left)) & 0xFF
        raw.append(ftype)
        raw.extend(filt)
        prev = cur
    return _PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + _chunk(b"IEND", b"")


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(f"SELFTEST_FAILED: {msg}")


def _run_selftest() -> None:
    good_manifest: dict[str, object] = {
        "scene_nodes": [
            {
                "name": "coast_asphalt_road",
                "role": "road_track",
                "geometry_type": "BufferGeometry",
                "has_base_color_tex": True,
                "has_normal_tex": True,
                "has_orm_or_roughness_tex": True,
                "has_ao_map": True,
                "has_uv1": True,
                "uv_stretch_ratio": 1.15,
            },
            {
                "name": "black_pine_cluster",
                "role": "tree_foliage",
                "geometry_type": "BufferGeometry",
                "has_base_color_tex": True,
                "has_normal_tex": True,
                "has_orm_or_roughness_tex": True,
            },
            {
                "name": "UCX_car_hull",
                "role": "vehicle_collider",
                "geometry_type": "CapsuleGeometry",
                "visible": False,
                "is_collision_proxy": True,
            },
        ],
        "textures": [
            {"name": "asphalt_albedo.ktx2", "slot": "baseColor", "encoding": "etc1s", "color_space": "srgb"},
            {
                "name": "asphalt_normal.ktx2",
                "slot": "normal",
                "encoding": "uastc",
                "color_space": "linear",
                "bad_unit_normal_ratio": 0.0,
            },
            {"name": "asphalt_orm.ktx2", "slot": "orm", "encoding": "uastc", "color_space": "linear"},
        ],
        "ibl": {
            "source_is_hdr_float": True,
            "pmrem_prefiltered": True,
            "peak_linear_y": 15.2,
            "lower_hemisphere_p10": 0.0032,
            "has_seam_or_pole_pinch": False,
        },
        "hud": {
            "controls": [{"id": "arcane-card-q", "tag": "div", "in_active_gameplay": True, "visible": True}],
            "html_snippet": "<details class='match-setup-drawer'><div class='body'><select></select></div></details>",
            "css_snippet": ".body { display: flex; } .match-setup-drawer:not([open]) .body { display: none; }",
        },
        "pipeline": {
            "tone_mapping": "ACESFilmicToneMapping",
            "aa_mode": "fxaa",
            "output_color_transform": False,
            "fxaa_after_render_output": True,
            "gtao_enabled": True,
            "gtao_applied_to": "indirect_builtin_ao_context",
            "gtao_denoise_in_rtt": True,
            "shadow_map_type": "PCFShadowMap",
            "arena_extent_m": 140.0,
            "csm_enabled": True,
            "bloom_enabled": True,
            "bloom_source": "emissive_mrt",
            "sky_sun_direction": [0.52, 0.42, -0.74],
            "directional_light_direction": [0.52, 0.42, -0.74],
        },
        "batching": {
            "frame_draw_calls": 84,
            "draw_call_budget": 150,
            "repeated_archetypes": [
                {"name": "coast_pine", "count": 64, "mode": "InstancedMesh"},
                {"name": "guardrail_kit", "count": 48, "mode": "BatchedMesh"},
            ],
        },
    }

    good_png = _encode_test_png_rgba(
        64,
        64,
        lambda x, y, w, h: (
            int(6 + 225 * ((x / (w - 1)) ** 1.8)),
            int(8 + 210 * ((x / (w - 1)) ** 1.8)),
            int(10 + 185 * ((x / (w - 1)) ** 1.6)),
            255,
        ),
    )
    res_ok = audit_aaa_render_gate(good_manifest, good_png)
    _require(res_ok["verdict"] == "PASS" and res_ok["max_allowed_blind_score"] == 10.0, f"good case failed: {res_ok}")

    # 验证 AT-01..AT-06 每一类玩具缺陷均独立触发 <= 4.0 FAIL 强否决
    toy_cases: list[tuple[str, dict[str, object], bytes | None]] = [
        (
            "AT-01",
            {**good_manifest, "scene_nodes": [{"name": "pine", "role": "tree", "geometry_type": "IcosahedronGeometry"}]},
            good_png,
        ),
        (
            "AT-02",
            {
                **good_manifest,
                "scene_nodes": [
                    {
                        "name": "lane",
                        "role": "lane_ground",
                        "geometry_type": "BufferGeometry",
                        "has_base_color_tex": True,
                        "has_normal_tex": True,
                        "has_orm_or_roughness_tex": True,
                        "has_ao_map": True,
                        "has_uv1": False,
                    }
                ],
            },
            good_png,
        ),
        (
            "AT-03",
            {
                **good_manifest,
                "textures": [
                    {
                        "name": "rock_normal.webp",
                        "slot": "normal",
                        "encoding": "lossy_vp8",
                        "color_space": "linear",
                        "bad_unit_normal_ratio": 0.0581,
                    }
                ],
            },
            good_png,
        ),
        (
            "AT-04",
            {**good_manifest, "ibl": {**good_manifest["ibl"], "source_is_hdr_float": False, "peak_linear_y": 1.0}},
            _encode_test_png_rgba(32, 32, lambda x, y, w, h: (90, 92, 95, 255)),
        ),
        (
            "AT-05",
            {
                **good_manifest,
                "hud": {
                    "controls": [],
                    "html_snippet": "<details class='drawer'><div class='b'><select></select></div></details>",
                    "css_snippet": ".b { display: flex; }",
                },
            },
            good_png,
        ),
        (
            "AT-06",
            {
                **good_manifest,
                "pipeline": {**good_manifest["pipeline"], "tone_mapping": "PBRNeutralToneMapping"},
                "batching": {
                    "frame_draw_calls": 260,
                    "draw_call_budget": 150,
                    "repeated_archetypes": [{"name": "tree", "count": 32, "mode": "Mesh"}],
                },
            },
            good_png,
        ),
    ]
    for expected_code, bad_m, bad_img in toy_cases:
        rep = audit_aaa_render_gate(bad_m, bad_img)
        codes = {h["code"] for h in rep["anti_toy_hits"]}
        _require(
            rep["verdict"] == "FAIL" and rep["max_allowed_blind_score"] == 4.0 and expected_code in codes,
            f"expected {expected_code} <=4.0 cap, got {rep}",
        )

    # 非玩具级管线缺口（例如 r186 弃用 PCFSoftShadowMap）封顶 6.5 FAIL
    pillar_only = {
        **good_manifest,
        "pipeline": {**good_manifest["pipeline"], "shadow_map_type": "PCFSoftShadowMap"},
    }
    rep_p = audit_aaa_render_gate(pillar_only, good_png)
    _require(rep_p["verdict"] == "FAIL" and rep_p["max_allowed_blind_score"] == 6.5, f"pillar cap mismatch: {rep_p}")

    # 损坏 zlib IDAT 流与抽屉外裸 <select> 同样优雅拦截不抛未捕获异常
    bad_idat_payload = b"corrupt_deflate_stream"
    bad_idat_crc = zlib.crc32(bad_idat_payload, zlib.crc32(b"IDAT")) & 0xFFFFFFFF
    corrupt_png = (
        good_png[:33]
        + struct.pack(">I4s", len(bad_idat_payload), b"IDAT")
        + bad_idat_payload
        + struct.pack(">I", bad_idat_crc)
        + good_png[-12:]
    )
    rep_corrupt = audit_aaa_render_gate(
        {**good_manifest, "hud": {"controls": [], "html_snippet": "<div class='hud'><select></select></div>"}},
        corrupt_png,
    )
    corrupt_codes = {h["code"] for h in rep_corrupt["anti_toy_hits"]}
    _require(
        rep_corrupt["verdict"] == "FAIL"
        and rep_corrupt["max_allowed_blind_score"] == 4.0
        and {"AT-05", "AT-06"}.issubset(corrupt_codes),
        f"corrupt/bare-select check failed: {rep_corrupt}",
    )

    # 压缩炸弹（4 MB 零流伪装 8x8 PNG）、截断 Adler32 与尾随垃圾字节均在上限内被 decode_png_rgba8 拒绝
    small_png = _encode_test_png_rgba(8, 8, lambda x, y, w, h: (20, 40, 60, 255))
    bomb_idat = zlib.compress(b"\x00" * (4 * 1024 * 1024), 9)
    valid_idat = zlib.compress((b"\x00" + b"\x10" * 32) * 8, 6)
    for bad_stream in (bomb_idat, valid_idat[:-2], valid_idat + b"EXTRA"):
        crc = zlib.crc32(bad_stream, zlib.crc32(b"IDAT")) & 0xFFFFFFFF
        crafted = small_png[:33] + struct.pack(">I4s", len(bad_stream), b"IDAT") + bad_stream + struct.pack(">I", crc) + small_png[-12:]
        rejected = False
        try:
            decode_png_rgba8(crafted)
        except ValueError:
            rejected = True
        _require(rejected, "malformed/bomb zlib stream should raise ValueError")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true", help="运行内置确定性自检")
    ap.add_argument("--manifest", type=Path, help="渲染管线与 HUD 清单 JSON")
    ap.add_argument("--screenshot", type=Path, help="可选 8-bit RGB/RGBA 实机截图 PNG")
    args = ap.parse_args(argv)

    if args.selftest:
        _run_selftest()
        print(json.dumps({"selftest": "PASS"}, ensure_ascii=False))
        return 0
    if args.manifest is None:
        ap.error("必须提供 --manifest <path.json> 或 --selftest")
    try:
        manifest = _load_strict_json(args.manifest.read_text(encoding="utf-8"))
        png_data = args.screenshot.read_bytes() if args.screenshot is not None else None
    except (OSError, UnicodeError, ValueError) as exc:
        print(json.dumps({"verdict": "FAIL", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    report = audit_aaa_render_gate(manifest, png_data)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
```

**依据**：[Three.js `r186` `RenderPipeline`／`GTAONode`／`CSMShadowNode` 源码契约](https://github.com/mrdoob/three.js/releases)、[W3C PNG 规范（ISO/IEC 15948 扫描线滤波）](https://www.w3.org/TR/png/)、[Nano Banana 3A 美术与反玩具红线](assets/nano-banana-3a-pipeline.md#anti-toy-blind-eval-redlines) 及 `Star-Rush-Reborn`／`MOBA-Like` 实机回传数据（2026-12-10 核实）。
