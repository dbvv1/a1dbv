# 网页拍摄模式与截图脚本

## 拍摄规范

- 拍摄模式：注入虚拟时钟，按种子开局，用固定 dt 反复调用主循环推进到指定时刻，摆到命名机位，渲染几帧预热（让 TAA、自适应曝光、阴影收敛）后截一帧。拍摄不依赖帧率和真实时间，软件渲染慢也能出图。主循环直接吃真实 dt 的作品同样适用，只要 dt 从虚拟时钟取。网页契约和脚本见下文；Unity 用 `Time.captureFramerate` 固定每帧时间，Unreal 用固定帧率启动参数（`-benchmark -fps=60`）或 Movie Render Queue，Godot 用 `--fixed-fps` 配合 `--write-movie`。
- 每个作品固定 3–4 个命名机位，对应参照里最有代表性的画面：正常游玩视角至少一个，另加一个“最大差距”视角。机位从参照图量出来（主角占屏高、地平线位置、视场角），不凭感觉摆。
- 手感看录像（即“操控证据”，测法见 [feel.md](feel.md) §5）：游戏内回放同一段输入脚本，按固定 dt 逐帧渲染成序列，ffmpeg 合成 60 fps。数“输入到第一处可见反馈”的帧数、反馈幅度和持续时间，与参照录像的同一动作逐帧对照。声音同段录下，听反馈是否和画面同帧到达。
- 每轮拍摄写进新建的独占目录，记下源码版本、机位、输入和渲染器原始字符串；渲染器分为 gpu／software／unknown，只有认得出硬件厂商的才算 gpu。固定画质档、关闭按帧率自动降级，manifest 记 `MAX_SAMPLES`、各向异性上限、纹理格式和实际画质档。云端软件图（如 SwiftShader）可用于迭代、目标图或软件档内的同机位对照，但不代替 a1dbv 三案换默认所需的本机真 GPU 整局 smoke 和帧耗，见[Skill §4](../SKILL.md#4-同机位对比非作者判定)。执行位置按项目当前约定；a1dbv 三案需要 WebGL2 的拍摄和 smoke 走本机已有 headless 接收端，按[游戏细则 §7](../../../../../../../docs/collaboration/game-taskbook.md#7-下发本机模型的游戏任务)，不要套用云端示例替代。
- **拍技能要对齐事件，不只对齐秒数**：先从原回放或模拟日志定位“谁、哪招、哪次施法、哪一 tick”，再用同一输入与机位拍两版。不要只搜 `castResolved`，MOBA-Like 的普攻也发这个事件；需核技能槽与技能 ID。[固定例](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/capture/session.ts#L24-L35)：seed 1、`input=march` 只给玩家一次移动命令，敌方机器人仍会行动。用原模拟和生产导航从 CPU 事件定位到敌方 Veyra Q 在 tick 653（60Hz 拍摄 frame 1306，`t=21.766667`），W 在 tick 517（frame 1034，`t=17.233333`）。要对照 v24 森林走道，两边都在独立拍摄页显式传 `lighting=forest-light-v1&materials=quiet-family-v1&scene=forest-lane-v1`，并保存完整 URL：拍摄页不继承主页默认，逐帧元数据也不记录场景开关。[入口解析](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/capture/client.ts#L61-L85)。这是双方各一名英雄、只含世界血条的两个独立候选取帧点，不是玩家施法、完整 HUD 或技能重叠画面；是否入镜、特效是否已经可见，要看两版实际截图，必要时补同段邻帧。
- **看图回路要快**：改一处到看到同机位前后图，一轮应在几分钟内。超过约半小时就先修回路：在项目允许的 headless 环境用固定档验证，拍摄做成一条可重复执行的命令，不把日常看图变成要排队、等独占 GPU 的任务。

### Godot Web：连续截图超时时，从玩家视口取关键帧

**游戏能启动、连续截图却超时时，先从实际玩家视口取关键帧，核构图、落点和动作姿态。** 确认实际运行的是项目 Web 导出并取得 WebGL 2 和渲染器；Godot 原生 `--headless` 的空渲染不能出图。在独立测试副本加观察器，保存 `RenderingServer.render_loop_enabled` 原值，暂设为 `false`，让原游戏继续处理输入和物理，不改变角色或相机姿势。

等玩家相机真正生效、角色达到指定支撑或动作状态后，**先连接一次性的 `RenderingServer.frame_post_draw` 回调，再调用 `RenderingServer.force_draw()`**；在回调内从实际玩家视口 `get_texture().get_image()` 保存 PNG，结束后恢复原开关。对照记录场景、分辨率、渲染器、物理 tick、姿态及相机完整变换和 FOV。比外观用重合的状态；比输入反馈另存按下、松开的 tick 和实测运动，不能将相差一拍的动作帧当严格同姿对照。

一次 Godot 4.8 Web Compatibility／SwiftShader 实验中，普通截图超时，而两版相机就绪后的 640×360 起点实画在角色姿态与相机变换上完全对齐，揭示高光抹掉细节并否决候选；初始化的过早帧无效。实际 W 键输入也引起角色移动。若从成包加观察器，逐条核原内容不变，仅增加测试入口；这仍是测试副本的真实软件关键帧，不是连续录像、帧耗或真人手感。依赖渲染历史的效果需要正常连画复验。

**换光向后，先验投影位置，再选图。** 同一静止机位实测，改方向光后第一次强制绘制已变色，柱影却仍在旧位置。对改动的光节点调用 `force_update_transform()`，让场景处理变换，完成一次真实预热绘制，再在下一次 `frame_post_draw` 读图。选一处已知遮挡物核影子落点；若仍不符，检查光路和后续帧，不以属性回读或固定等待帧数代替验证。

**地面出现细环，先分开查纹理、投影和环境遮蔽。** 固定机位与姿态，只关方向光阴影：细环消失说明与阴影渲染路径有关，不能直接判为贴图或自阴影错误；Compatibility 开关阴影还会改变光照混合方式。恢复阴影后，只增大 `shadow_normal_bias` 在本例就减轻了细环；换机位还要看投影是否脱离物体。测 SSAO 时也只切开关，比较接触点、远处受光平面和原阴影区：一次 4.8 Web 实测中远处平面比脚边暗得更多，只看整图变暗会高估接触改善。

**依据**：[Godot 4.8 RenderingServer](https://docs.godotengine.org/en/4.8/classes/class_renderingserver.html)（暂停绘制、强制绘制、post-draw 信号）、[Viewport.get_texture](https://docs.godotengine.org/en/4.8/classes/class_viewport.html#class-viewport-method-get-texture)（过早读取会返回黑帧或旧帧）、[Texture2D.get_image](https://docs.godotengine.org/en/4.8/classes/class_texture2d.html#class-texture2d-method-get-image)（读回有开销），核实 2026-12-30；[Node3D.force_update_transform](https://docs.godotengine.org/en/4.8/classes/class_node3d.html#class-node3d-method-force-update-transform)、[阴影偏移与 Compatibility 混合](https://docs.godotengine.org/en/4.8/tutorials/3d/lights_and_shadows.html#tweaking-shadow-bias)、[SSAO](https://docs.godotengine.org/en/4.8/tutorials/3d/environment_and_post_processing.html#screen-space-ambient-occlusion-ssao)，结合上述软件 Web 对照核实 2026-12-31。

## 游戏侧契约

拍摄模式只换时钟和相机、不改玩法；正常游玩路径不受影响。

| 参数 | 作用 |
|---|---|
| `shot=<机位名>` | 进入拍摄模式：停掉 rAF 主循环，改用虚拟时钟，相机摆到命名机位 |
| `seed=<n>`、`t=<秒>` | 按种子开局，以固定 dt（如 1/60 秒）反复调用主循环的更新函数，推进到第 t 秒；可选 `input=<名>` 回放输入脚本 |
| `frames=<n>` | 录像：从 t 起每推进一个 dt 渲染一帧，共 n 帧，每帧等脚本取走 |

- 主循环里凡是读 `performance.now()`、`Date.now()` 或 rAF 时间戳的地方都改成读同一个时钟对象；拍摄模式把它换成虚拟时钟。已有固定步长模拟层的作品直接按 tick 推进。输入脚本由游戏自己回放，拍摄端不模拟键鼠。
- 截图前额外渲染 8–16 帧预热，让 TAA、自适应曝光和阴影收敛。
- 渲染完置 `window.__shot = { ready: true, t, renderer, build }`：`renderer` 是 `WEBGL_debug_renderer_info` 的原始字符串（扩展不可用时为空串），`build` 是源码提交或 bundle 文件名。录像时每帧递增 `frame`，脚本截完调 `window.__shotNext()`。
- 机位表放在作品代码里（位置、朝向、视场角、分辨率），名字和 `docs/quality.md` 一致。

## 脚本起点（Playwright，headless：无可见窗口、不模拟键鼠）

```js
import { chromium } from 'playwright'; // ≥1.49：channel 'chromium' 才是可用 GPU 的新版 headless
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

// node capture.mjs <页面地址> <输出根目录> <机位1,机位2,...>
const [base, outRoot, shotList = 'default'] = process.argv.slice(2);

// 只有认得出硬件厂商的才算 gpu；空串和隐私泛称记 unknown
const classify = (r) =>
  /swiftshader|llvmpipe|softpipe|software|basic render/i.test(r) ? 'software'
  : /nvidia|geforce|radeon|amd|intel|apple|adreno|mali/i.test(r) ? 'gpu'
  : 'unknown';

// 一轮一个独占目录，所有机位写进同一目录；已存在就报错，不混入旧帧
const runDir = join(outRoot, new Date().toISOString().replace(/[:.]/g, '-'));
mkdirSync(runDir, { recursive: false });

const browser = await chromium.launch({ channel: 'chromium', args: ['--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
const shots = [];
for (const shot of shotList.split(',')) {
  const url = new URL(base);
  Object.entries({ shot, seed: '1', t: '10' }).forEach(([k, v]) => url.searchParams.set(k, v));
  await page.goto(url.href);
  await page.waitForFunction(() => window.__shot?.ready, null, { timeout: 120_000 });
  const { renderer, build, t } = await page.evaluate(() => window.__shot);
  const cls = classify(renderer);
  await page.screenshot({ path: join(runDir, `${shot}.png`) });
  shots.push({ shot, url: url.href, t, build, renderer, class: cls });
}
writeFileSync(join(runDir, 'manifest.json'), JSON.stringify(shots, null, 2));
await browser.close();
```

- 对比只用 manifest 里同一 `class` 的结果。`outRoot` 要先存在。
- 软件渲染参数按环境已有授权启用；固定画质、关闭按帧率降级后，软件渲染图（本机或云端）可用于软件档内迭代和同机位预审；真 GPU 换默认与完整 smoke 要求见 [SKILL §4](../SKILL.md#4-同机位对比非作者判定)。
- 录像：循环“等 `frame` 递增 → `screenshot` → `__shotNext()`”写进同一个运行目录，再 `ffmpeg -framerate 60 -i %05d.png -c:v libx264 -pix_fmt yuv420p out.mp4`。
- 拍摄模式由虚拟时钟推进，不依赖帧率，也不需要窗口在前台。

**依据**：[Playwright 浏览器文档](https://playwright.dev/docs/browsers)（`channel: 'chromium'` 的新 headless）；[RenderScreenshot](https://renderscreenshot.com/glossary/webgl-headless) 与 [Dave Snider](https://davesnider.com/gputests) 对 headless WebGL／GPU 的实测；[MDN：WEBGL_debug_renderer_info](https://developer.mozilla.org/en-US/docs/Web/API/WEBGL_debug_renderer_info)（扩展可能因隐私设置不可用）；2026-10-27 在 Windows＋RTX 5070 上实测新版 headless 取得 NVIDIA 渲染器、旧 headless shell 只得到 SwiftShader。核实 2026-10-27。
