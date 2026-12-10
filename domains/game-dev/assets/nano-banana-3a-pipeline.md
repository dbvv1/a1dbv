# Gemini Nano Banana 3A 全链路游戏美术管线：生图契约、零手修 PBR／HDRI／三视图派生与反玩具门禁

> 适用场景：单人程序员、无专职美术、不做逐像素修图或刷权重；面向 WebGPU / Three.js `r180+`（含 `0.186.x`）与 Unity／Unreal PBR 工程。授权总表见 [03 资产管线总览](../03-generative-ai-in-games.md)，去塑料味调光见 [材质与特效](materials.md#five-step-aaa-anti-plastic-lookdev)，无头洗模与 `UCX_` 碰撞壳见 [3D 模块](3d.md)。

<a id="nano-banana-3a-overview"></a>

## 30 秒结论：生图只产高信息母版，入引擎前必过确定性几何／辐射度管线

**✅ 将 `gemini-nano-banana-3` 与 `gemini-3-pro-image`（Nano Banana Pro）严格定位为「视觉标杆与高信息栅格母版生成器」，严禁把生图直出像素直接挂入 PBR 材质槽或天空盒。** 即使提示词写明 `seamless tileable` 或 `360 equirectangular`，生图首尾边界仍残留跨边阶跃、局部炭黑死区（线性 `Y < 0.016`）、极点横向方差与 8 位高光硬截断（`sRGB = 255`）。所有母版入引擎前必须经本地确定性脚本完成环面余弦消缝、线性保色度去光、同源法线／ORM 派生、`2:1` 极点收敛与自适应 RLE `.hdr` 扩动态、以及正交三视图水平基线锁齐，再压入 KTX2 或衔接合规 Image-to-3D 洗模门禁。

```mermaid
flowchart LR
  NB["Nano Banana 3 / Pro<br/>四类生图母版"] --> A1["16:9 Target Look<br/>光比与黑电平标尺"]
  NB --> A2["1:1 正交俯视 Albedo<br/>原生 2K 无损 PNG"]
  NB --> A3["2:1 全景天空母版<br/>自定义 2048x1024"]
  NB --> A4["16:9 正交三视图 / 原生 RGBA<br/>#808080 底或透明底"]
  A1 --> P0["target-look<br/>P5/P95 线性亮度 + RMS 对比度<br/>实机灰雾与死黑门禁"]
  A2 --> P1["pbr-derive<br/>环面余弦消缝 + 线性去光<br/>Scharr 法线 + 线性 ORM"]
  P1 --> K1["toktx KTX2 双轨压缩<br/>BaseColor: sRGB<br/>Normal/ORM: UASTC Linear"]
  A3 --> P2["hdri-prepare<br/>2:1 重采样 + 经度消缝<br/>极点收敛 + RLE .hdr"]
  P2 --> K2["Three.js r180+ HDRLoader<br/>+ PMREMGenerator IBL"]
  A4 --> P3["ortho-slice<br/>三视口切分 + 0 px 基线锁齐"]
  P3 --> K3["合规 Image-to-3D / 参数源<br/>+ 无头 LOD / UCX_ 洗模"]
  P0 --> G["gate-audit 离线门禁<br/>KTX2 DFD + GLB 反玩具红线"]
  K1 --> G
  K2 --> G
  K3 --> G
```

| 资产母版类别 | 评级与主力型号 | API／提示词硬契约 | 本地零手修必经工序 | 撤回与回退条件 |
|---|---|---|---|---|
| **3A Target Look 概念标杆** | ✅ `gemini-3-pro-image` 或 `gemini-nano-banana-3`（`thinking_level: "high"`） | `16:9`、`2K` `image/png`；锁主／补／轮廓光比 `4:1:2`、近中远大气退晕与地表微粗糙度破形；**禁烤文字 HUD** | `target-look`：提取线性光 `P5` 黑电平、`P95` 高光与 `RMS` 对比度并校验实机截图是否灰雾化；不拿概念图冒充运行帧 | 同机位实机复现不出主光层次时先压填光与装饰，不叠无效后处理 |
| **无缝可平铺 PBR 材质母版** | ✅ `gemini-nano-banana-3`（原生 `2K` PNG，**禁 `8K UPSCALE`**） | `1:1`、`90° orthographic top-down`、均匀阴天漫射、零定向投影、零高光、零暗角 | `pbr-derive`：环面余弦消缝 → 线性 `Y∈[0.016,0.687]` 保色度去光 → 周期高度场派生 `OpenGL +Y` 法线与 `ORM` → `toktx` UASTC 线性压缩 | 多材质拼合 Trim Sheet 或大色块涂装图禁用大核匀光，回参数源或分层母版 |
| **360° Equirectangular 天空盒** | 🧪 `gemini-nano-banana-3`（省略 `aspect_ratio`，自定义 `2048x1024`） | `2:1` 经纬球面全景、无前景物、无画框；**严禁误传 `21:9`（`~2.33:1`）** | `hdri-prepare`：`2:1` 线性重采样 → `±180°` 经度闭合 → 极点余弦收敛 → 高光肩部逆色调映射导出 Radiance 自适应 RLE `.hdr` | 强几何室内反射改用 Poly Haven CC0 `.hdr` 或引擎 Reflection Probe |
| **正交三视图与透明 UI 图标** | 🧪 `gemini-nano-banana-3`（三视图 `#808080` 底；UI 开 `v1beta` `background: "transparent"` 或 `svg_layering`） | `16:9` 并排正／侧／背正交三视图、零透视、零落地阴影；图标走原生 RGBA 或可编辑分层 SVG | `ortho-slice`：边框背景估计 → 三视口连通切分与裁边拦截 → 锁齐头脚水平基线（`0 px` 高度漂移）后送多视图 3D 重建 | 变形角色或复杂镂空件反投影粘连时，退回 CC0 标准骨架或 Blender 参数白模 |

<a id="anti-toy-blind-eval-redlines"></a>

### 「反玩具（Anti-Toy）」独立盲评硬红线（强制 ≤ 4.0 / 10 FAIL）

**进入可玩切片或默认分支的 3D／Web3D 场景，凡命中以下五条「玩具级自嗨」红线之一，独立盲评一律强制封顶 `≤ 4.0 / 10` 并判 `FAIL`：**

1. **原始几何冒充具象资产**：用球体、二十面体、胶囊或未造型方块直接充当树木、植被、岩石或角色主体；
2. **无纹理纯色平板**：地表、路面或主体建筑仅设 `baseColorFactor`，缺 `baseColorTexture` 及线性 `normalTexture`／`metallicRoughnessTexture`（`ORM`）；
3. **带缝／烤死阴影／拉伸贴纸墙**：墙地贴图留有平铺十字接缝、UV 严重拉伸模糊，或把强定向死黑阴影烤进 BaseColor；
4. **LDR 死灰环境光与极点撕裂**：把 8 位 PNG／JPG 天空图直喂 `PMREMGenerator`（高光硬钳 `≤ 1.0` 致金属与湿路面死灰），或保留 `±180°` 垂直裂逢与天顶星状极点捏合（Pole Pinch）；
5. **原生 HTML 表单冒充游戏 HUD**：在画面上直接叠未样式化的浏览器原生 `<select>`、`<input>` 或默认表单按钮充当游戏 HUD。

## Gemini Nano Banana 3 / Pro 四类母版 API 契约与三方避坑（2026-12-10 核实）

**新建生图与分层编辑管线默认采用 `gemini-nano-banana-3`（同时支持 `Interactions API` 与 `generateContent API`，API 无免费档），多参考复杂构图与人物比例精控保留 `gemini-3-pro-image` 对照。** `gemini-nano-banana-3`（2026-12-08 发布）维持与 `2.1` 相同单价（输入 `$1.50/M tokens`、文本／思考 `$7.50/M tokens`、图像输出 `$30.00/M tokens`，Batch API 半价 `$15.00/M`；`1K` `1,120 tokens ≈ $0.0336`、`2K` `1,680 tokens ≈ $0.0504`、`4K` `3,780 tokens ≈ $0.1134`、`8K` `11,340 tokens ≈ $0.3402`；全系同时嵌 [SynthID](https://deepmind.google/technologies/synthid/) 水印与 C2PA 内容凭证），原生生成 `1K`/`2K` 并支持升频至 `4K`/`8K`，新增 `response_format.background: "transparent"` 原生 RGBA 透明、3–6 层全画布分层（Layer 0 补全纯背景＋Layers 1..N 同坐标透明前景）、`task: "svg_layering"` 可编辑分层 SVG 及二值 PNG 硬遮罩局部编辑。

- **⛔ 禁用采样参数、透明 JPEG 与遮罩格式拦截**：传入旧脚本的 `temperature`、`topP`、`topK`、`seed`、`logprobs` 或 `responseLogprobs`，或同时设 `"background": "transparent"` 与 `"mime_type": "image/jpeg"`，均直接返回 `HTTP 400 INVALID_ARGUMENT`；企业端配置指向 `location="global"`。二值遮罩（白改黑保）必须为与**不透明底图**完全同像素尺寸的无损 PNG（有损遮罩或透明底图均被拒绝，单轮最多配对 1 张 `base_image`＋1 张遮罩）。
- **⛔ Equirectangular `2:1` 缺失枚举与 Three.js `r180+` `HDRLoader`／`KTX2Loader` 迁移**：预设 `aspect_ratio` 枚举（`1:1`、`3:2`、`2:3`、`3:4`、`4:3`、`1:4`、`4:1`、`4:5`、`5:4`、`1:8`、`8:1`、`9:16`、`16:9`、`21:9`）无 `2:1`，误用 `21:9` 会得 `~2.33:1` 致球面纵向挤压；官方指南要求自定义像素尺寸时**省略 `aspect_ratio`** 并在 `generation_config.image_config.image_size` 指定 `"2048x1024"`，再经 `hdri-prepare` 导出 Radiance 自适应 RLE `.hdr`。Three.js `r180+`（含 `0.186.x`）已将 `RGBELoader` 重命名为 `HDRLoader`（旧名打印弃用警告），运行端统一改用 `three/addons/loaders/HDRLoader.js` 配 `PMREMGenerator.fromEquirectangular()`；`WebGPURenderer` 下 `KTX2Loader.detectSupportAsync()` 亦已弃用，须在 `await renderer.init()` 后同步调用 `ktx2Loader.detectSupport(renderer)`。
- **⚠️ `8K UPSCALE` 微纹理柔化与三视图微漂移**：开发者社区实测反馈 `gemini-nano-banana-3` 的 `task: "upscale"` 与 `8K` 输出在高频颗粒上存在涂抹柔化退步，PBR 贴图母版应直出原生 `2K` 无损 `image/png`；单画布正交三视图进多视图 3D 重建前须用 `ortho-slice` 消除跨视口像素高度漂移。

**依据**：[Google AI Studio Nano Banana 3 文档](https://aistudio.google.com/docs/models/gemini-nano-banana-3)、[Google Cloud Nano Banana 3 官方规格](https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-3)、[Google Cloud 开发者指南](https://cloud.google.com/blog/topics/developers-practitioners/devs-guide-to-nano-banana-3)、[Google 官方发布公告](https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/)、[Three.js 官方迁移指南（179 → 180）](https://github.com/mrdoob/three.js/wiki/Migration-Guide) 及 [Google AI 开发者论坛 `8K UPSCALE` 反馈](https://discuss.ai.google.com/t/nano-banana-3-is-the-worst-bring-back-nano-banana-pro-for-character-edit/211586)（2026-12-10 核实）。

## Image-to-3D 高精 GLB 商用授权第一道门与 KTX2 压缩规范（2026-12-10 核实）

**选 Image-to-3D 先核「下游烘焙／去背／特征依赖＋地域输出禁令＋默认透明模式」，选 KTX2 先按「sRGB 颜色图 vs 线性数据图」分轨。**

| 方案与环节 | 评级 | 能力与硬件门槛 | 商用授权／工程接入硬红线 |
|---|---|---|---|
| **[`microsoft/TRELLIS.2`](https://github.com/microsoft/trellis.2)**（4B O-Voxel） | 👀 评估（含非商用依赖） | 支持开曲面、非流形与 BaseColor／Roughness／Metallic／Opacity 全 PBR GLB；官方仅验 Linux＋`≥ 24 GB` 显存 | **主仓与权重虽为 MIT，但带纹理导出 `o_voxel.postprocess.to_glb` UV 光栅化依赖 NVIDIA 非商用 `nvdiffrast`（`nvdiffrec` 仅预览）、默认去背 `briaai/RMBG-2.0` 为 `CC BY-NC` 且必选 `DINOv3` 须单独核权（见 [Issue #22](https://github.com/microsoft/TRELLIS.2/issues/22)）**；商用须替换为纯 PyTorch 光栅化与 MIT 去背（如 `BiRefNet`）或仅取白模，且默认导出 GLB `alphaMode` 恒为 `"OPAQUE"` |
| **[`Tencent-Hunyuan/Hunyuan3D-2.1`](https://github.com/tencent-hunyuan/hunyuan3d-2.1)**（Shape＋Paint） | 👀 评估（地域禁发输出） | 开源权重与 PBR 纹理合成；显存需 `10 GB`（白模）／`21 GB`（纹理）／`29 GB`（全链路） | 受 [Hunyuan3D-2.1 社区许可证](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE) `§1(l)` 与 `§5(c)` 约束：**明文禁止在欧盟（EU）、英国（UK）与韩国（South Korea）使用模型或分发／展示生成的 `Output`**，且含 `1 亿 MAU` 门槛；全球发行项目严禁混入 |
| **TripoSR（MIT） vs 付费私有 API（Tripo P2.0／H3.1、Meshy 7.1／T2.5）** | ✅ 采用（按精度分级） | `TripoSR` 纯 MIT 低显存快速灰模；近景高精刚体走私有商用档 `Tripo P2.0/H3.1`（开 `delight`）或 `Meshy 7.1/T2.5` | 避开 `Tripo` 免费公开禁商用档与 `Meshy` 免费 `CC BY 4.0` 漏署名风险；导出后接 [3D 无头洗模与 `UCX_` 闭合凸包脚本](3d.md) |
| **Khronos KTX2（`toktx` 双轨压缩）** | ✅ 采用 | GPU 常驻压缩（`KHR_texture_basisu`）较未压缩 `RGBA8`（`32 bpp`）省 `75%`（`UASTC 8 bpp`）以上显存；宽高须为 `4` 的整数倍 | **严禁把 `Normal` 或 `ORM (R=AO, G=Roughness, B=Metallic)` 压成 `ETC1S`**；数据图强制 `--encode uastc --uastc_quality 4 --uastc_rdo_l 0.25 --uastc_rdo_d 65536 --zcmp 22 --assign_oetf linear --assign_primaries none` |

**依据**：[`microsoft/TRELLIS.2` 仓库](https://github.com/microsoft/trellis.2) 与 [Issue #22](https://github.com/microsoft/TRELLIS.2/issues/22)、[`Tencent-Hunyuan/Hunyuan3D-2.1` 仓库](https://github.com/tencent-hunyuan/hunyuan3d-2.1) 与 [Hunyuan3D-2.1 社区许可证原文](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE)、[Khronos KTX Artist Guide](https://github.com/KhronosGroup/3D-Formats-Guidelines/blob/main/KTXArtistGuide.md) 及 [KTX 2.0 规范](https://github.khronos.org/KTX-Specification/ktxspec.v2.html)（2026-12-10 核实）。

<a id="nano-banana-zero-dep-pipeline-script"></a>

## 零依赖本地全自动转换与反玩具门禁脚本（纯 Python 3.10+ 标准库）

**将下方脚本保存为 `tools/nano_banana_aaa_pipeline.py`，零第三方依赖完成五项确定性后处理与离线门禁：** `target-look`（提取整帧线性光 `P5` 黑电平、`P95` 高光、`RMS` 对比度与 `Y < 0.005` 死黑占比，区分于固有色贴图 `Y ≥ 0.016` 反照率下限，拦截实机灰雾化／死黑碾压）、`pbr-derive`（严格 8 位非隔行 PNG 校验、环面余弦消缝、线性保色度去光、同源 `OpenGL +Y` 法线＋线性 `ORM`＋`toktx` 清单）、`hdri-prepare`（`2:1` 周期重采样、`±180°` 消缝、极点收敛与 Radiance 新式自适应 RLE `.hdr` 高光扩展）、`ortho-slice`（三视口连通切分与 `0 px` 头脚基线锁齐 `RGBA` 导出）及 `gate-audit`（校验 `.ktx2` Basic DFD v2 线性／色域／编码模型与 `.glb` 缓冲越界、三角形整除、图元材质与纹理索引绑定、法线／UV、面数预算、`TRELLIS.2` `OPAQUE` 陷阱及反玩具材质红线）。脚本提供 `--selftest` 离线确定性自检；在线 `gemini-nano-banana-3` 云端耗时、外部 `toktx` 二进制转码及目标游戏仓 Three.js／WebGPU 实机渲染表现与帧率均标为**「未验证」**。
