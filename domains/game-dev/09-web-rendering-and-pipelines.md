# 09 Web 渲染方案与资产解耦

> 回答两个核心问题：**① 为什么网页 3D 游戏反复“越改越灰或沦为缝合怪”？② 3D 美术／动作如何与 Web 运行时解耦，并按画质目标选对 2026 Web 渲染管线？**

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
  A["1. 上游现代资产与动作生产<br/>现代 PBR 角色/枪械/模块建筑<br/>(生成式 3D+Blender 重拓 / 合规扫描库)<br/>＋ 专用持枪战术动捕"] --> B["2. 引擎无关交付合同<br/>glTF 2.0 GLB（米制 Y-up）<br/>EXT_meshopt_compression + 量化<br/>KTX2 (BasisU) 纹理＋材质复用"]
  B --> C["3. 可替换 Web 渲染底座<br/>Three WebGPU/TSL<br/>或 Babylon 9 / PlayCanvas"]
  C --> D["4. 四道视觉反负优化门禁<br/>锁同机位 → 像素预筛 →<br/>双序盲评 → 非补偿否决"]
```

- **传输与显存规范**：面向 Web 传输和真机帧稳态，静态与骨骼动画网格优先 **`EXT_meshopt_compression` ＋ `KHR_mesh_quantization`**（解码器仅 ~32 KB，WASM SIMD 约 `1 GB/s` 级解码且同时压缩骨骼动画/变形目标；`Draco` 解码显著偏慢，仅保留给纯静态扫描件），贴图压成 **`KTX2`** 减显存（[glTF 资产规范](assets/3d.md#engine-agnostic-glb-contract)）。
- **禁止“半吊子换件”**：当主场景 80% 仍为程序方块壳时，切忌只塞入少量写实岩石和老旧人形；要么成组替换同风格现代套件（主角＋枪＋1P 手臂＋持枪动捕＋站房立面＋地形一次到位），要么先用同风格中景重塑打底。

<a id="tone-mapping-calibration"></a>

## 5. 色调映射与后处理防发灰校准红线

**色调映射只决定高光滚落与色域映射规则，绝不能“直接换上 `AgX` 就以为更电影感”。**

| 色调映射路线 | 适用场景 | 典型误用与防发灰校准规则 |
|---|---|---|
| **`Khronos PBR Neutral`** | 需要精确还原贴图固有色、避免色相漂移与过饱和发灰的写实 PBR 资产展示（[Khronos 官方说明](https://www.khronos.org/news/press/khronos-pbr-neutral-tone-mapper-released-for-true-to-life-color-rendering-of-3d-products)） | 动态范围极宽的强逆光/霓虹爆炸场景高光过渡较陡，需配柔和光源衰减 |
| **`ACESFilmic`** | 强明暗反差、冷暖对撞强烈的硬朗战术／工业夜景与雪地日光场景 | 低饱和暗景易轻微压暗吃细节，禁止为此把环境底光硬抬到 `>0.4` |
| **`AgXToneMapping`** | 高亮度色彩保持自然不偏色的宽动态 HDR 管线 | **严禁配合高强度 `HemisphereLight`＋高 `envIntensity`＋大半径屏幕 AO 直接套用**，否则会把暗部阴影黑电平抬灰（如第 9 批实测 `P5: 18.31 → 49.92`、`RMS: 50.7 → 34.31`） |

**强制硬约束**：任何渲染后端、HDRI、AO 或 Tone Mapping 改动后，必须先运行 [`visual_pregate.py`](templates/.claude/skills/game-quality-pass/scripts/visual_pregate.py) 对照旧基线同机位核对暗部底线、对比度与饱和度，未通过前不进入下一步优化（完整门禁流程见 [02 视觉反负优化四道门](02-verification-and-playtesting.md#visual-anti-regression-gates)）。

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

## 8. Three.js `r187+` WebGPU + TSL 生产起手样板与高频模型幻觉防呆

**大模型最常在 Three.js WebGPU 项目里写出过时甚至直接报错的四类旧 API：**
- **后处理容器改名（`r183+`）**：旧 `EffectComposer`（GLSL Pass 链）无法在 `WebGPURenderer` 运行；`r183` 起节点式后处理正式类名为 **`THREE.RenderPipeline`**（旧名 `PostProcessing` 仅留弃用警告）。
- **链式调用移除（`#29187` Tree-shaking 改造）**：禁止再写 `scenePassColor.fxaa()`，现统一改为从 `three/addons/tsl/display/` 按需导入纯函数 **`fxaa(outputNode)`、`bloom(colorNode)`**；`viewportTopLeft` 已更名为 `viewportUV`（翻转用 `viewportUV.flipY()`）。
- **计时器换代**：`THREE.Clock` 已标记弃用，新循环统一改用 **`THREE.Timer`**（每帧 `timer.update(timestamp)` 后读 `timer.getDelta()`）。
- **资产解码器漏挂**：导出带 `EXT_meshopt_compression` 与 `KTX2` 的 GLB 后，必须在首次 `loader.loadAsync` 前完成 `await renderer.init()` 与 `ktx2Loader.detectSupport(renderer)`。

可直接放进项目 `AGENTS.md` 或渲染入口对齐契约的 `three@0.187.0` 最小生产骨架：

```js
import * as THREE from 'three/webgpu';
import { pass } from 'three/tsl';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

export async function createWebGpuStage(canvas, scene, camera) {
  const renderer = new THREE.WebGPURenderer({ canvas, antialias: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.toneMapping = THREE.PBRNeutralToneMapping; // 还原固有色，防盲开 AgX 暗部抬灰
  renderer.toneMappingExposure = 1.0;
  await renderer.init();

  // 1. 引擎无关 GLB 解耦加载链（Meshopt + KTX2 GPU 压缩纹理）
  const ktx2 = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(renderer);
  const gltfLoader = new GLTFLoader().setKTX2Loader(ktx2).setMeshoptDecoder(MeshoptDecoder);

  // 2. r183+ / r187 节点图后处理管线（保持默认 <=4 个 RGBA16Float 附件预算）
  const pipeline = new THREE.RenderPipeline(renderer);
  const scenePass = pass(scene, camera);
  const sceneColor = scenePass.getTextureNode('output');
  const bloomPass = bloom(sceneColor, 0.25, 0.4, 0.85);
  pipeline.outputNode = fxaa(sceneColor.add(bloomPass));

  // 3. 用 THREE.Timer 替代已弃用的 THREE.Clock
  const timer = new THREE.Timer();
  renderer.setAnimationLoop((timestamp) => {
    timer.update(timestamp);
    const dt = Math.min(timer.getDelta(), 0.05);
    scene.userData.onTick?.(dt);
    pipeline.render();
  });

  return { renderer, pipeline, gltfLoader, timer };
}
```

**依据**：[Three.js 官方 Migration Guide（2026-12-04 更新）](https://github.com/mrdoob/three.js/wiki/Migration-Guide)、[Three.js WebGPU Post-Processing `RenderPipeline` 指南](https://threejsresources.com/webgpu/post-processing)、[Khronos PBR Neutral 规范](https://www.khronos.org/news/press/khronos-pbr-neutral-tone-mapper-released-for-true-to-life-color-rendering-of-3d-products)；核实截至 2026-12-08。
