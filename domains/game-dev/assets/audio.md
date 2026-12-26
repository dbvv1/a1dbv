# 音频：先拆成可修改的事件、段落和台词

> 面向单人程序员、无音频人员、不做人工音频修补；配音、混音、谱源与供给边界详见 [WP6 研究记录](../../../docs/research/2026-10-14-game-wp6-audio.md)。

## 没有音频人员时：先做一组能辨认的玩法反馈

**目标：** 第一批只交一组同风格的关键事件声音，例如轻碰／中碰；每片有许可源、处理配方、事件映射和回退。能听清事件差别，比堆积大量 WAV 更重要。

**做法：**
1. 列事件 ID、触发时机、优先级和同屏并发上限，再从合法成套声源或 jsfxr 选短反馈。已有合格声音保留；只有缺独特声源时才比较离线生成，不把运行时生成当固定音效生产方案。
2. 保留源件，脚本做裁剪、规格转换和有限参数变体；版本化配方与 manifest。不要用多轮随机生成代替“只降低这一类声音的刺耳感”。
3. 真实玩法事件触发音效，区分释放、命中与受伤。浏览器样本未就绪／解码失败时按既有策略即时回退；暂停／中断的一次性事件丢弃，恢复后不补播陈旧碰撞。
4. 用同一段玩法对比新旧混音，听辨轻重、重复疲劳、关键反馈被遮盖与并发峰值，再调参数。文件能解码、构建成功、没有异常，都不能代替听过；未听到就写未验；本仓案例换默认按游戏细则§6第3条，先过响度与削波检查，试听可换后补，不将听感写成已验。

**一个失败反例：** 把“运行 WAV 与 manifest 可重建且字节相同”当成音效品质通过。Star 的源重建证明了可复现，不能回答中档碰撞实战是否好辨、连续擦碰是否烦躁、最终混音是否遮盖关键反馈；这些在原接收记录仍是缺口，不能用工程通过补成听验通过。[^audio-practical-case]

**可直接用的工具／命令：** 在 Star-Rush-Reborn 的干净独立 checkout 内，已有 Python 3、ffmpeg 与项目依赖时运行；这不是 a1dbv 根目录命令。脚本会重写生成的运行音频／manifest，构建也会更新输出，先保全未提交修改和上一组对照，勿在正在拍摄或工作的 checkout 执行。处理脚本重建运行衍生音，构建选项用于同事件比较，不代表已听验。

```sh
python3 prepare-impact-audio.py
npm run build
# 对照：合成源；或完全不打包／请求采样音
STAR_RUSH_RAIL_SOURCE=synth-v1 npm run build
STAR_RUSH_RAIL_SOURCE=procedural npm run build
```

Windows PowerShell 可先用 `$env:STAR_RUSH_RAIL_SOURCE='synth-v1'` 再构建，回默认前移除该环境变量。每次构建产物单独保存，不能把最终一次构建当三份对照。[配方和许可源][rail-source]说明输入；[构建与接收说明][rail-master]说明默认选择。交给 AI 时明确“哪几个事件、同一玩法段落、哪些片要保留、谁负责听验”。本节不计新增声音或覆盖率。

[^audio-practical-case]: Star 源重建 `af569f88309a31c9000965eb879b079ff9955631`，[源与配方][rail-source]；运行状态门禁 `a6e3cf4323fc61df0772f09b0b29adfd3bdd833b`，[实现](https://github.com/dbvv1/Star-Rush-Reborn/blob/a6e3cf4323fc61df0772f09b0b29adfd3bdd833b/audio.js)。沿用 2026-10-25／26 的工程证据和未听验边界，不声称本轮重跑或新部署。

**AI 制作中，把声音接入与音效挑选分别留证。** Pantoframe 用生成器给同一事件做数个变体，由作者听后决定留下哪一个；Junya 按小节边界切循环，让配乐随首领阶段在拍点切换，作者仍认为配乐缺乏个性。该团队还遇到标题页一暂停，总混音跟着归零。按上文的同段对照试听，另在标题、暂停恢复与第一次进入战斗实际录音。若执行环境只能测峰值、静音及触发时刻，可以发现信号丢失，最终音色选择明确留给能听见成品的一方。此处是作者报告与方法推断，未复听这两部作品。[Pantoframe 制作复盘](https://dolobgames.itch.io/pantoframe/devlog/1779821/directing-the-directors-cut-how-one-human-and-one-ai-agent-made-pantoframe-in-4-days) · [Junya 作者工作日志](https://neoautark.itch.io/junya/devlog/1781786/junya-devlog-a-diary-of-four-days-directing-ai-agents)（2026-11-19 核实）

<a id="web-scene-mix"></a>

## 网页整场景混音：总线、声部和场景状态一起改

**🧪 先在原生 Web Audio 图里分清优先级，再决定缺哪种声源。** Saltline 源码把 world／near／amb／dry／music 分流，室内外混响与表面脚步共用场景语义；Evensong 分 world／UI／music／voice，限制世界声部、为 UI 留容量，语音压低音乐，暂停只静音世界而保留菜单反馈。它们展示可组合的机制，不证明该参数适合所有游戏。

做法：以 `GainNode` 建总线，单声源拥有包络、空间衰减与退出路径；同类事件限额，超额时先淡出低优先级旧声。对话／危险提示出现时平滑调整背景增益，恢复时避免突跳；延迟解码与缓存只改变资源供给，不补播过去的事件。一个场景内先统一雨、脚步、枪声与音乐的远近关系，再换零散样本。Evensong 当前实现含录音、ElevenLabs 和标为 CC0 的音源，不能归为全程序合成，也不能把文件可下载当作可复用许可。

脚步选声先信接触事件的表面与介质结果，不再只按 x/z 重查地面积水覆盖它；否则上层干金属可能发出下层水声。正常地面、高低重叠和查询失败的原代码反例见[共享接触结果](materials.md#web-scene-recipe)。

**替换脚步音效，先核音库槽宽格式，再在同一地面连走两步：**
- **切片前置校验**：同名 WAV 能解码不代表满足播放器切片规则；按槽随机取片的播放器须校验总时长至少含一个完整槽，不达标或解码未完成时在选片前直接走合成回退。
- **两步偏移反例**：《雪线回波》封存版按 0.5 s 分槽（每次播 0.49 s），喂入 0.4 s 音频时第一步从 0 s 起播，第二步偏移即算出 `NaN` 抛错；喂入 0.5 s／1.0 s 对照则正常固定或双槽轮换（封存版若启动取件 404 还会直接中断初始化）。
- **依据**（2026-11-25 核实）：[固定选择与回退](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-pale-signal/src/audio.js#L133-L184) · [启动取件](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-pale-signal/src/main.js#L37-L50) · [Web Audio 起播](https://www.w3.org/TR/webaudio-1.0/#dom-audiobuffersourcenode-start) · [Web IDL 对无效偏移的限制](https://webidl.spec.whatwg.org/#es-double)。

失败反例：把总线压缩器或“无削波”当成听感通过。限制峰值仍可能让环境遮住换弹、让 UI 随暂停消失，或使旧声在恢复后补播。分别验正确事件、暂停／重开生命周期、响度／削波与真实试听；未做的保留未验。

**工具：** 浏览器原生 `AudioContext`／`GainNode`／`DynamicsCompressorNode` 足够实现基础分流与增益，沿现有合法样本和混音映射，不为试此机制迁移中间件。[MDN GainNode 创建与增益](https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/createGain)给出接口；源码参照为 [Saltline 音频实际实现](https://github.com/realcodebear/saltline-fable-5.2/blob/09c51774cd77aad750bd2d6c42af2b1020cb668d/index.html#L5928)和 [Evensong 音频模块](https://evensong-phi.vercel.app/src/audio/audio.js)。（2026-11-12 核源码）。

**让装饰声让出播放资格，不只让出音量：**
- **慢帧吞音根因**：同一渲染回调追赶多个模拟 tick 时共用一个音频时钟；若可选出手装饰声写进普通声的 `25 ms` 限流窗，下一 tick 的关键命中反馈就会被直接挤掉。
- **配额隔离与核验**：装饰声不占普通起播预算，仅计入全局声部上限并在满载时最先让位；通过 `npm test -- tests/client/audio-critical.test.ts` 核对命中／护盾 `source.start` 时点，并用 `ffmpeg -i pair.wav -af ebur128=peak=true -f null -` 检查紧邻峰值（详见[慢帧反例记录](https://github.com/dbvv1/MOBA-Like/blob/79bdb57439d2ca3e49c6560271d4a598999f5ac5/docs/audio-critical.md)）。

**结算提示没响，先查它有没有被调度，不要先加大音量。** 若结算声为枪声／命中反馈让路，按声部类别和实际增益判定，不用「还有节点存活」一票否决。FPS-Like 的[回合提示候选](https://github.com/dbvv1/FPS-Like/blob/f3ddecdd26cd4a702e2d81515f6fb85d06f734f0/src/candidates/offline-training-v1/render/audio.ts#L87-L155)反例：在假音频输出中，无脚步时结算声起播；敌人恰在 13 m 脚步半径上，脚步增益为零，但创建的节点使一次性结算声被跳过。验收用同一超时结算对照三段：无冲突、只有零增益脚步、真实枪声／命中重叠；同时记结算事件、跳过原因与结算声是否起播。前两段应起播，第三段应保留原关键反馈并压掉可选提示；不因此给接近静音的声部设一条通用听觉阈值。2026-11-21，受控音频探针，不是浏览器录音或试听；未进入默认。

**先分「听不听得到」和「听起来隔不隔墙」。** FPS-Like 现有模拟用墙体射线决定敌声是否可听；声音层只收通过的事件 ID，再按距离与方向播放。受控探针复用原观察和播放代码，分别让墙体查询返回有墙／无墙：40 m 半径的枪声在 20 m 处仅无墙可听，在 12 m 处两路都播放，送入同样的 0.105 增益。若要加隔墙音色，只给原本可听的声音加低通或额外衰减；别用室内混响代替遮挡，也别因此让玩家或机器人收到原本不该听见的事件。试听先用同一位置、距离和武器的有墙／无墙两段，再另验原不可听点仍静音。见[可听判定](https://github.com/dbvv1/FPS-Like/blob/445b93b119c5780fae7faae1515f0a06ca43b73c/src/candidates/offline-training-v1/sim/game.ts#L244-L252)、[播放消费者](https://github.com/dbvv1/FPS-Like/blob/445b93b119c5780fae7faae1515f0a06ca43b73c/src/candidates/offline-training-v1/render/audio.ts#L33-L57)（2026-11-18，本端假音频输出与受控墙体查询；未验真实几何角点或试听，未改游戏）。

**会动的门要用当前状态算遮声。** 固定玩家耳位和同一持续声源，让射线穿过门洞中央；保持距离与混音设置不变，逐次比较门关、门开、暂停。复用项目已有的场景射线并传入本帧门的位置，给声源的 `GainNode` 平滑改目标值。《余压》的马达挡住时乘 0.24，`setTargetAtTime` 时间常数 0.12 s，可作起点，不是听觉阈值。反例：相距 5 m 时，原射线带门状态查到关闭的门距耳位 2.04 m、开启后无遮挡；只查静态几何，两次都返回 5 m。原音频代码接到的目标增益为关门 0.01016、开门 0.04233、开门暂停 0.0001。先核这三个状态，再用相同站位试听开关门，检查衰减是否还保留方位提示。依据：[射线与动态门](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-afterpressure/src/sim.mjs#L117-L142) · [持续马达混音](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-afterpressure/src/audio.mjs#L127-L137)。 2026-11-25，原代码配假 AudioContext 的定点检查，未录音试听。

### 按每条录音的事件标记截取对照片段

**做法：** 在实际经过关键点时，把里程／tick／事件和该次录制起点后的秒数一起保存。按各自标记裁出同一逻辑区间，不跨 A/B 共用秒数。先核报告对应的文件名、字节数和时间单调性，再以 `ffprobe -show_entries format=duration` 核时长；例如标记落在 12.5–18.1 秒的这一条，用 `ffmpeg -i mix.webm -af 'atrim=start=12.5:end=18.1,asetpts=PTS-STARTPTS,ebur128=peak=true' -f null -` 核该段原幅响度与真峰。比较刹车、撞栏等瞬态时，还须有相同事件序列；只有里程对齐的两次驾驶，可比较环境声所在区段，不能把不同事件当成混音遮蔽。

**失败反例：** [Star 已记录的旧录音失败](https://github.com/dbvv1/Star-Rush-Reborn/blob/2f10cf9b0b8b5a83fcc28968113fdd4b0702af18/assets/coast-ambience/README.md#verification-status)用 HUD 比赛时间 19–34 秒裁软件 WebGL 的实时 WebM，实际仍未到入淡的 380 m。固定[脚本](https://github.com/dbvv1/Star-Rush-Reborn/blob/2f10cf9b0b8b5a83fcc28968113fdd4b0702af18/tests/coast-ambience-browser.mjs#L128-L168)在两路分别记录 380／420／620／660 m 的录音时间；旧 WebM 只取压缩后的 SFX 总线，不含音乐，也不是同输入回放。实物无标记时可用同期画面的实到位置核对，无法对齐应保留未验；只有资产、控制量、脚本或截图不能补成真实混音。此处核固定文档和实现，未取到原录音、未实听。

<a id="cue-onset-mask"></a>

### 短提示音要分别检查起音与主体

整段频谱的最大峰不一定属于起音。先固定同一次事件，导出提示和竞争背景的原幅分轨，分别看前几十毫秒和动作完成段，再决定要不要让背景的某个频带短时退让。忽略起音、只按整段峰值切一个频带，可能给尾部腾了空间，最早的提示仍被盖住。没有实际遮蔽或删一层装饰声就能解决时，不加动态均衡。

**可复算的反例：** [FPS 检修站原始合成器](https://github.com/dbvv1/FPS-Like/blob/7b7065bb935f9261a41e3b0d45f7988eb50d362d/src/candidates/offline-training-v1/render/synth.ts)的确认音是 48 kHz、190 ms 的单声道干声。对前 25 ms 和整段分别加 Hann 窗、取实 FFT 平方和：起音有 99.8% 落在 250–500 Hz，整段却有 89.7% 落在 1–2 kHz。两窗最强频点分别为 400、约 1079 Hz；这些数值指加窗样本，不是听觉阈值。

在同一份合成背景上做三路 CPU 对照：48 kHz，NumPy `default_rng(20261225).normal(0,.12,48000)`，从第 24000 个零基样本起对齐提示；背景单独处理，提示原样。以两个已预热的 RBJ peaking EQ（Q=1.1、中心衰减 8 dB）试窄带让位。下表为相对未经处理背景的**带内能量变化**；各窗口内单独加 Hann 窗，按上述 FFT 方法求比值后取 `10 log10`。

| 背景处理 | 0–25 ms，250–500 Hz | 60–140 ms，1–2 kHz | 同一后窗，3–5 kHz |
|---|---:|---:|---:|
| 全带统一压低 8 dB | −8.00 dB | −8.00 dB | −8.00 dB |
| 固定 1080 Hz 均衡 | −0.86 dB | −5.14 dB | −0.64 dB |
| 起音用 400 Hz，25–30 ms 线性交叉淡入 1080 Hz 均衡输出 | −6.33 dB | −5.14 dB | −0.64 dB |

这是诊断办法，不是游戏预设。实际候选先试旁路、减装饰层、全带和分段窄带四个选项，用相同输入、不调大提示，盲听「开始／取消／确认／无事件」；记录错认和误报，也听背景是否抽动。UE 5.8 [多带动态处理与外部键控](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/Synthesis/FSubmixEffectMultibandCompressor-?application_version=5.8)可分别控制频带；[GameSoundCon 2025 动态混音工作坊](https://info.audiokinetic.com/gamesoundcon-2025)区分游戏状态驱动和信号侧链。上表为事件定时均衡实验，未运行 UE／Wwise、未取实战背景、未做玩家听辨，不据此改默认。（2026-12-25）

### 重叠提示各自持有混音焦点

**目标：** 交战提示、语音和暂停同时发生时，背景只退到当前需要的程度；一个提示结束不能提前盖回另一个。将语音／关键动作对背景的压低与暂停、玩家音量分别接在不同的增益节点，不共用一个会互相覆盖的目标值。

**做法：** 给每个压低请求存来源、深度和结束时刻；结束或取消时只释放自己的请求。用音频时钟在请求变化和最近到期时重算活动请求的最大深度；先保持当前增益，再平滑过渡。例如弱压低 5 秒，中途插入强压低 1 秒，强提示结束应回到弱压低而非直接放回原音量。切场／重开清旧请求，暂停仍保留界面反馈。若游戏明确只需要单一独占焦点，用一个请求即可，不必加混音框架。

**失败反例：** 单个「当前深度＋结束时间」不能表达独立重叠：[Evensong 音频模块](https://evensong-phi.vercel.app/src/audio/audio.js)的 `duck` 会忽略更短的弱请求，延长较长的弱请求时沿用原深度；若先弱后强且强者更短，会用强者的结束时刻安排直接恢复。取固定源码的原 `duck` 与 `hold`，用替身增益节点记录调度：弱请求从第 10 秒到 15 秒，强请求从 11 秒到 12 秒，原实现于第 12 秒安排目标增益 1。核实于 2026-11-13，源 SHA-256 同下。

**可用工具：** 从本案已有音频测试入口，用假音频时钟重放「弱长→强短」「强长→弱短」「取消强请求仍保留弱请求」「全清后恢复」四组；对真实混音录一段重叠事件，再用 `ffmpeg -hide_banner -i mix.wav -af 'ebur128=peak=true' -f null -` 核输出、用耳朵核关键提示是否被盖住。压低的是背景，不是关键提示自身。

**短重叠另查提示期间的背景，不只看最终峰值。** 用相同背景分别重放强提示单发、强后接弱、弱后接强；以强提示起音对齐，比同一时刻的背景总线电平，再在实际混音中听它是否被遮住。[Redrock 固定回调](https://github.com/StarKnightt/redrock/blob/028846ab4adf44358ce389f7f3a48738fc574f0b/src/audio/index.js#L327-L353)中，强事件单发在第 42 ms 的增益仍为 0.50，若在第 30 ms 插入弱事件则变为 0.90（压缩前约高 5.1 dB）；倒序在第 42 ms 为 0.50。替身增益节点只验证原调度，不是音频渲染或试听。（本端函数对照，2026-11-23。）

<a id="combat-mix-ducking-voice-stealing-guard"></a>

### 可直接复用的战斗混音器：多租户让位、声部抢占与程序化合成护栏

**✅ 把上述三条实证防线（多租户让位租约、零增益前置剔除、微淡出无爆音抢占）收口为单一确定性调度器，并对程序化合成器强制加 `Number.isFinite` 与峰值余量护栏。** 单人程序让 AI 写 WebAudio 合成音效时，除上文混音竞争外，还常写出四类底层信号事故：① 计算切片偏移或滤波器截止频率出现 `NaN`/`<= 0` 直接抛 `RangeError`/`TypeError` 炸断主循环；② 多个振荡器满幅相加（`gain = 1.0`）把总线顶到 `+6 dBFS` 硬削波；③ 合成枪声／爆炸带直流偏置（DC Offset），停播瞬间产生低频噗声（须串 `30 Hz` 高通或确保包络归零）；④ 每帧在主线程调 `Math.random()` 现填白噪声缓冲引发 GC 抖动（应启动期用固定种子预烘 1 秒循环噪声 `AudioBuffer` 复用）。

以下零依赖 TypeScript `CombatAudioMixer` 已通过「弱长 10–15 s 嵌套强短 11–12 s 回退 `0.6`」「`0` 增益远距脚步拒收」与「`15 ms` 线性斜坡抢占低优装饰声」全部单元验证，可直接接入原生 `AudioContext` 或假时钟单测：

```ts
export type VoiceCategory = 'critical' | 'tactical' | 'cosmetic';

export interface GainParamLike {
  value: number;
  cancelScheduledValues(t: number): void;
  setValueAtTime(v: number, t: number): void;
  setTargetAtTime(target: number, t: number, tau: number): void;
  linearRampToValueAtTime(v: number, endT: number): void;
}

export interface ActiveVoice {
  id: string;
  category: VoiceCategory;
  effectiveGain: number;
  expiresAtSec: number;
  gainParam: GainParamLike;
  stop(whenSec: number): void;
}

const VOICE_RANK: Record<VoiceCategory, number> = { critical: 3, tactical: 2, cosmetic: 1 };

export class CombatAudioMixer {
  private readonly leases = new Map<string, { targetGain: number; expiresAtSec: number }>();
  private readonly voices: ActiveVoice[] = [];
  private lastTacticalSec = -Infinity;
  private busTarget = 1.0;

  constructor(
    private readonly duckedBusGain: GainParamLike, // 接 BGM / 环境底噪总线，绝不压关键提示自身
    private readonly maxVoices = 16,
    private readonly tacticalThrottleSec = 0.025   // 25 ms 限流仅管 tactical，cosmetic 不抢配额
  ) {}

  /** 多租户混音让位：重叠期间取最深压低值；短强提示到期后平滑退回仍存活的长弱提示 */
  acquireDuckLease(id: string, targetGain: number, durationSec: number, nowSec: number): void {
    if (!Number.isFinite(targetGain) || !Number.isFinite(durationSec) || durationSec <= 0) return;
    this.leases.set(id, { targetGain: Math.max(0.05, Math.min(1.0, targetGain)), expiresAtSec: nowSec + durationSec });
    this.reconcileDuckBus(nowSec);
  }

  reconcileDuckBus(nowSec: number): number {
    for (const [id, l] of this.leases) if (l.expiresAtSec <= nowSec) this.leases.delete(id);
    let desired = 1.0;
    for (const l of this.leases.values()) desired = Math.min(desired, l.targetGain);
    if (Math.abs(desired - this.busTarget) > 1e-4) {
      this.duckedBusGain.cancelScheduledValues(nowSec);
      this.duckedBusGain.setValueAtTime(this.busTarget, nowSec);
      // 快压（25 ms）保瞬态清晰，慢放（140 ms）防呼吸抽吸感
      this.duckedBusGain.setTargetAtTime(desired, nowSec, desired < this.busTarget ? 0.025 : 0.14);
      this.busTarget = desired;
    }
    return desired;
  }

  /** 声部准入与抢占：剔除 <1e-3 近零增益幽灵节点；满载时仅用 15 ms 微淡出抢占低优/低增益旧声 */
  admitVoice(v: ActiveVoice, nowSec: number): { admitted: boolean; reason: string } {
    for (let i = this.voices.length - 1; i >= 0; i--) {
      if (this.voices[i]!.expiresAtSec <= nowSec) this.voices.splice(i, 1);
    }
    if (!Number.isFinite(v.effectiveGain) || v.effectiveGain < 1e-3) {
      return { admitted: false, reason: 'inaudible-culled' };
    }
    if (v.category === 'tactical' && nowSec - this.lastTacticalSec < this.tacticalThrottleSec) {
      return { admitted: false, reason: 'tactical-throttled' };
    }
    if (this.voices.length >= this.maxVoices) {
      let victim = -1, minScore = Infinity;
      for (let i = 0; i < this.voices.length; i++) {
        const cur = this.voices[i]!;
        if (VOICE_RANK[cur.category] > VOICE_RANK[v.category]) continue;
        if (VOICE_RANK[cur.category] === VOICE_RANK[v.category] && cur.effectiveGain >= v.effectiveGain) continue;
        const score = VOICE_RANK[cur.category] * 10 + cur.effectiveGain;
        if (score < minScore) { minScore = score; victim = i; }
      }
      if (victim === -1) return { admitted: false, reason: 'pool-saturated' };
      const [evicted] = this.voices.splice(victim, 1);
      evicted!.gainParam.cancelScheduledValues(nowSec);
      evicted!.gainParam.setValueAtTime(evicted!.effectiveGain, nowSec);
      evicted!.gainParam.linearRampToValueAtTime(0.0001, nowSec + 0.015);
      evicted!.stop(nowSec + 0.016);
    }
    if (v.category === 'tactical') this.lastTacticalSec = nowSec;
    this.voices.push(v);
    return { admitted: true, reason: 'ok' };
  }

  /** 切场或重开对局时清空全部旧租约与残留声部 */
  resetAll(nowSec: number): void {
    this.leases.clear();
    this.reconcileDuckBus(nowSec);
    for (const v of this.voices) v.stop(nowSec);
    this.voices.length = 0;
    this.lastTacticalSec = -Infinity;
  }
}
```

<a id="first-shot-audio-onset"></a>

### 首枪迟响：分开扣弹、音频排程和波形起音

**先用同一真实输入复跑首枪与后续单发，不要看到晚响就先挪音效调用。** 给一次射击记扣弹事件、提交的音频起点和最终录音的起音；对有弹首枪与空仓各跑一次，空仓不得出现实弹声。先固定同一素材、混音、站位和音频输出；排程晚就查事件路径，排程准但起音晚就看素材前静音、包络和总线。若要比较浏览器音频时钟与性能时间，用 `getOutputTimestamp()` 的成对值换算；最终录音以同一录制链的同步标记对齐，不直接把页面日志从 WAV 采样时刻相减。用 Audacity 或波形查看器核相同判读窗口，并试听实际首枪；录音不能由 `drawMs` 或 `source.start()` 日志替代。

**反例：相同的迟响不等于相同的故障。** 48 kHz 合成 WAV 对照中，晚排程 2,160 样本与准时排程但素材前置 2,160 个静音样本，起音都晚 45 ms；只有前一种该把调度往前移。《雪线回波》[封存版](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-pale-signal/src/main.js#L442-L461)在扣弹后还跑弹道和曳光才叫音频；[后续本机单次试验](../../../docs/collaboration/demo-trial-20261117.md#第七批11-25质量实验四线推进地形采样人物资产动作品质与关卡骨架)同时改了音频触发与材质预热，不能用其中的提交时间差判定两者各自贡献。依据：[Web Audio 时钟映射](https://www.w3.org/TR/webaudio-1.0/#dom-audiocontext-getoutputtimestamp)； 2026-11-26，合成 PCM 负对照，未复测游戏录音或设备延迟。

### 先分短事件和持续状态，再预算解码内存

**目标：** 首次进入战斗不迟播枪声，过场切段不断拍，长音乐不把内存挤满。把压缩音频的下载体积当运行内存，或把全部声音统一排队等待解码，都会错估这两件事。

**做法：** 解锁前的短事件过期即丢弃；循环环境声保留当前状态，解锁后只启动仍有效的循环。语音／过场音乐按当前场景时间取偏移，切场或跳过后撤销旧请求，不能从头补播。音乐交接用音频时钟预约，在需要下一段前才解码；保留正在播放、已预约和即将进入的段落，其他段落释放。Evensong 的 `voice`／`lineBuffer`／`musicGo` 展示了这些不同路径：迟到语音从当前偏移进入，已超过台词末端的跳过；`musicKeep` 按状态保留解码缓冲，而不是把全部段落永久缓存。这是源码机制，不是本端试听结论。

**失败反例：** 只在载入页显示“全部音频已下载”，随后同时解码所有配乐。93 秒、48 kHz、双声道 float32 的单段 PCM 就约 34.06 MiB，四段约 136 MiB，还不含压缩源、混响、活动节点及其他资源。将采样率降到 32 kHz 会节省内存但也截掉 16 kHz 以上内容，应先减少同时驻留段数，而非盲降所有声源质量。

**可用命令：** 在自己的授权素材上运行；先核媒体时长／采样率，再按 AudioContext 的实际解码采样率计算预算，最后测整段输出的响度与真峰值。不要把单条素材通过当成混音总线通过。

```sh
ffprobe -v error -select_streams a:0 -show_entries stream=sample_rate,channels:format=duration -of json mix.wav
python3 -c 'print(93 * 48000 * 2 * 4 / 1048576)' # 34.06 MiB，仅 PCM 数据
ffmpeg -hide_banner -i mix.wav -af 'ebur128=peak=true' -f null -
```

音频时钟／迟到事件接口从原声音模块接入，不增加独立播放框架。上述 FFmpeg 滤镜已用 1 秒合成正弦验证入口可执行，未测三案混音或试听；素材合法性、事件同步、削波／响度和听感分开判断。[Evensong 实现](https://evensong-phi.vercel.app/src/audio/audio.js)核实 2026-11-12，响应 SHA256 `dbd6630e3e42abbce160c15f3b42ef1aaf2074fb4a43bdaa7f6b1793b2bbf8e7`；无复制许可确认，仅借机制。

## 30 秒结论

| 你的需求 | 先做什么 | 何时换路线 |
|---|---|---|
| UI、短反馈、通用音效 | ✅ 成套许可资源或 jsfxr，按单事件交付 | 缺独特声源时再评估 SFX 生成 |
| 扩充一套游戏音效 | ✅ 保留已过权利／玩法验收的子集，只替换新类别或不合的声音家族 | 整体风格不合、许可不接受或必须人工精修时，换供给／缩范围 |
| 新增风格化状态提示 | 🧪 比较合格声源的固定状态变体与新素材 | 需真实材质身份、变调破坏性格或仍难辨时换源 |
| 游戏配乐 | ✅ 先定出场密度；新增状态先找配套版本／兼容分轨 | 允许主题重演绎才比较参考生成；要原曲原样加层不换整曲 |
| 角色配音 | 👀 固定授权音色，按台词 ID 离线生产 | 关键表演不成立或音色停供时，缩小范围／换方案 |
| 运行时生成 | ⛔ 固定内容不用现场生成 | 只有开放对话等核心玩法确需未知内容时再评估 |

选型先过许可，再看合格资产成本；逐项型号、价格、声音供应与复核期限见 [WP6 动态事实表](../../../docs/research/2026-10-14-game-wp6-audio.md#九动态事实表2026-10-14-补核)。

## 当前最高水平

**先保住合格声音，再按缺口换供给或组织方式。** 下表覆盖整页选择，不把单音质量、成曲偏好或编辑接口当作完整游戏音频管线胜负。近期生成上限分别参考独立短音横评、YuE2 固定版本的成曲／符号编辑（2026-10-22核实）、Eleven v4 2026-09 同句偏好；音乐与语音的独立编辑研究限制“改对目标就保住其余”的推断。制作参照采用 Fretless、Cairn 等具名作者实践，旧作品只支持仍适用的具体机制。

| 主要选择 | 领先替代与比较依据 | 决定与撤回条件 |
|---|---|---|
| 成套 UI／短反馈供给 | OpenSFX／Roguesphere 保合格子集；Eleven SFX v2、Stable Audio 3 与 ControlFoley 补独特声源 | ✅ 许可包／jsfxr 优先；语义或整体风格不合才换族，非商业权重不进发行默认 |
| 参考短音：变体还是局部修补 | 原独立横评区分参考生成与局部编辑；QuAP 也有优化不升分反例 | ✅ 小改保母版参数处理；新音色才👀参考生成，不能用修补高分承诺整段身份 |
| 机器改速／状态提示 | Pixel Wheels 固定变调；Factorio 分离撞击间隔与连续底声 | ✅ 固定含义先于随机变体；大改速按事件重排／兼容层混合，破坏声音性格就换源 |
| 音乐来源与同主题改曲 | 对照 Music v2.5／Suno v6、YuE2 重演绎与合法谱源固定渲染候选，MuseCPEval 提供保留性诊断 | ✅ 合格录音／兼容分轨优先，已有合法谱源才👀固定渲染二改，允许重演绎才生成，主题或拍点漂移则撤回 |
| 音乐出场密度 | C418 的留白设计与 Minecraft 后续频率选择 | ✅ 长驻留先比较间隔，不靠增轨填满；留白失去节奏／情绪就恢复连续 |
| 完整片段还是自适应分层 | FTL 对齐交叉淡化、Factorio 状态切换、SuperTuxKart 普通／快版 | ✅ 少量完整片段起步；连续强度确有价值且供得出兼容版本才分层，缺源不靠全曲提速补齐 |
| 跟随什么、何时切 | 角色处境／当前视图反例，Unity DSP／UE Quartz | ✅ 先定状态依据与稳定窗口，再排乐句；过期请求取消，重要反馈不等拍点 |
| 音乐是否反过来改玩法 | Mini Metro 双向调度、Mini Motorways 收紧耦合，Fretless 音乐战斗 | 🧪 仅节律确为核心且能重验规则时共同调度；普通战斗保玩法时序 |
| 纯文本、拟声还是配音 | Celeste／Springbound 的角色声源与讲话节奏；当前 TTS 表演候选 | ✅ 文本足够时可用拟声／有限提示；依赖可理解语音或具体表演才升完整配音 |
| 连续角色补句 | Eleven v4 场景上下文、Qwen 固定角色、F5 区间编辑；SpeechEditBench 分任务／语言反例 | ✅ 最短完整表演段验收；单句优先但邻句接不上就扩大重生，改字正确不等于角色保留 |
| 定位、宽度和混音密度 | RoboRaid 分层、Cogmind 场景调参、Overwatch 辨识；HARDCORE MECHA／Cairn 焦点与 Returnal 动态范围 | ✅ 定位核心／空间宽度分别选源，先减装饰再让位；下混丢信息、抽吸或遮危险就撤回，不强制全部 mono |
| 原生还是 FMOD／Wwise | Unity／UE 原生职责，对照 Fretless 的模块编排、markers 与现场混音 | ✅ 简单系统原生；反复编排成为瓶颈才🧪中间件，仍需源件与工程维护，不因专业作品采用就升级 |
| 离线、运行时与最终交付 | Fortnite 实际实时语音仅证明采用；XAG、端到端延迟与最低设备约束 | ✅ 固定内容离线；未知对话确为玩法才评估 runtime，缓存／回退／许可／视觉替代及设备验收均保留 |

同一商业游戏的整套资产接受率、同主题多状态与跨语言连续表演听感仍须实测；许可、最低设备、低音量／单声道／无声和回退门槛见[整页证据卡](../../../docs/research/2026-10-14-game-wp6-audio.md#整页收口供给编辑与组织方式分开比较)。

## 先采用什么

**✅ UI 和短反馈先找成套资源或用参数化合成；独特环境、音乐主题与角色台词才增加生成模型。** 音效按事件、音乐按出场方式选曲目或可切换段落、配音按角色和台词 ID 生产，默认离线导出固定音频；运行时负责触发、随机变体、混音和节拍调度。Kenney 指定 CC0 包与 jsfxr 已有明确许可路线，没必要为每次点击重跑模型。

玩法脚本引用逻辑音频 ID，素材路径和版本留在映射表；生成新版本只改映射，保留原音频和来源；声源语义、旋律发展、戏剧表演与授权问题无法靠程序参数修补。注意商业音频 API 的分品类条款差异：以 [ElevenLabs API](https://elevenlabs.io/api)（2026-12-04 核实）为例，付费接口生成的语音（TTS）与音效（SFX）自带商用许可，但 **ElevenLabs Music 用于游戏、影视、电视与广告发行须另签专项商业授权**，切勿按同一 API Key 默认通算权利。

**✅ 已有声音合格，就不为扩充内容整包重做。** OpenSFX实际保留并重授权部分旧声音，替换缺口后仍修正公交映射；Roguesphere按玻璃／金属的声音身份局部换源。整套风格不合或缺口必须人工音频精修时，再换完整供给或收窄题材。详见[成套供给与二改证据](../../../docs/research/2026-10-14-game-wp6-audio.md#成套音效供给保留合格子集再替换缺口)。

AI可核逐件来源、事件映射、缺口及脚本处理；瓶颈是声音身份和连续游玩的耐听，人须试听决定保留／替换／删除。参数检查或“有73个槽”都不能替代成套质量验收。

## 可复制制作起点：短样本与现有程序声混合

**✅ 通用短反馈先做一条可修改的资产链：保留许可源与处理配方，只把选中的运行片接到真实事件；已有合适的合成层继续用。** Star-Rush已做到源资产、规格二改、加载打包及轻碰事件运行，可作为实现起点；最终混音听感仍未验收。（见[固定源件与接收说明][rail-source]、[WP6 证据](../../../docs/research/2026-10-14-game-wp6-audio.md#制作回流短样本与程序声混合)）

```mermaid
flowchart LR
  A["玩法事件与声音目标"] --> B["许可源与候选"]
  B --> C["可编辑处理脚本"]
  C --> D["运行片与事件映射"]
  D --> E["加载打包与真实事件"]
  E --> F["规格二改与回归"]
  F --> G["最终混音听验"]
  G -->|换源或调参后复验| C
```

**可复现默认：普通构建已启用 Kenney CC0 碰撞片，程序合成声保留为即时回退：**
- **确定性构建与环境变量切换**：[源重建版本 `af569f8`][rail-master] 从 CC0 OGG 按配方产出字节一致的 WAV 与 manifest，默认随 `npm run build` 打包；可用 `STAR_RUSH_RAIL_SOURCE=synth-v1` 或 `procedural` 切换对照，未知枚举值直接令构建失败而非静默回退。
- **运行态门禁**：仅当 `AudioContext` 处于 `running` 且样本未就绪／解码失败时才回退程序声；暂停期间丢弃一次性碰撞，不由碰撞事件强行 `resume()`（见 [运行状态门禁](https://github.com/dbvv1/Star-Rush-Reborn/blob/a6e3cf4323fc61df0772f09adfd3bdd833b/audio.js) 与 [WP6 接收范围](../../../docs/research/2026-10-14-game-wp6-audio.md#制作回流短样本与程序声混合)）。

### 从哪几件产物开始

以下以已做出的轻／中金属碰撞说明每步交什么，不要求别的游戏沿用赛车阈值。

| 步骤 | 程序员／Agent可直接完成的产物 | 本例如何继续修改 |
|---|---|---|
| 事件与规格 | 写清声音表达什么、何时发声、和哪些现有层同播，再选短音／循环／定位方式 | 只补护栏瞬态，保发动机、轮胎与音乐；不为换音源改碰撞物理 |
| 来源与候选 | 保存许可原文、原始文件、来源与hash；候选先按语义和预算筛，再试听 | [Kenney Impact Sounds](https://kenney.nl/assets/impact-sounds) 1.0中4个CC0原OGG保留；轻000／轻001／中000／重000可回选，Kenney 构建选轻000与中000入运行包。标签是选材依据，不是听感判定 |
| 可编辑处理 | [处理脚本][rail-recipe]保源转出mono、22050Hz、PCM16 WAV，并更新manifest；样本构建直接用衍生文件 | 在游戏仓库运行 `python3 prepare-impact-audio.py` 才需ffmpeg；改源选择后重做、构建。两运行片共28,394B，未把4候选全塞进包 |
| 加载与打包 | [播放器][rail-player]接原SFX总线；[构建入口][rail-pack]生成内容哈希URL、静态文件及Worker精确路由 | 异步解码；尚未ready或失败，本次事件立即用原程序声而不追补；样本与原护栏噪声二选一，避免意外叠响 |
| 真实事件 | 在真实玩法中核事件类别、所选资源和最终混音；[定向测试][rail-tests]守住映射与打包 | F2已见两片ready及轻碰计数；中档真实事件仍待接收。测试替身只证明逻辑，不能证明听到的材质或力度 |
| 第二次规格修改 | 保旧源与回退，让同一链承受新需求，不另建素材平台 | 已实际从v1单档改v2轻／中两档；复用既有 `impact > 5` 界线，未改0.7触发阈值和160ms冷却。这是做过的规格二改，非听后改善 |
| 最终接收 | 在实际输出设备、完整混音和连续玩法中决定留／换／删；修改后重验相同事件 | 先听两档能否辨识，再听反复擦碰是否烦扰和遮掉必要信号；沿页末设备验收，不用波形或播放计数代签 |

### 为什么当前用WAV混合，而不是直接换整套

| 选择 | 当前决定与代价 | 何时换 |
|---|---|---|
| **短WAV＋已有程序化层** | ✅ 本例样本构建采用。小体积、固定PCM规格方便校验与原生解码；仅补缺口，不重做发动机／音乐。已解码PCM仍占内存 | 这是两个短瞬态的选择，不是整套音频格式规范；变成长音乐或大量样本时重新算下载与解码预算 |
| 原OGG直接运行 | 👀 保留为源／备选。压缩传输有价值，但需核目标浏览器解码及实际部署；压缩文件更小不代表解码后常驻内存同比更小 | 多片或长片使体积成为实际瓶颈，且设备解码已验，再比较；不为两个小片增加格式分支 |
| 全程序化 | ✅ 保留已有层和回退。无需这批下载，参数容易二改；代价是要设计足够清楚的材质与力度 | 合成已经表达目标就不必换；需要真实材质但调不出来，才补许可样本 |
| AI生成补缺 | 👀 适合现有声库没有的独特身份，沿下文三档核权利与候选；增加生成、淘汰、风格统一和听验成本 | 本例未调用，不把Kenney CC0称作AI生成，也没有证据说生成比当前样本更好 |

音乐、配音与空间声源按本页各自路线选，不把单声道短碰撞规格扩到整页。

**已有样本与可重建合成源，能在同一混音下比较。** 历史[固定接收版本][rail-synth]只纳入另一份本地交付的确定性模态／噪声配方与两WAV，保留原播放器；上面的固定默认版本沿用这条替代构建入口。每次样本构建只打包一对，轻／中界线、gain0.15、生命周期与回退不变，没有整支采用候选原来的交叉淡化和强度增益，因此可先判断源差异，再决定是否改混音。

合成配方可重建并做时长二改，源复现与两种构建链已检查；最终声音尚未听，不能据此判定哪组音色更好。它不是AI音频生成，也没有通用再分发许可：原说明仅称随项目条款，仓库未见独立LICENSE，不能套Kenney CC0。外部读者可借制作机制，复制这些合成资产前须另核授权。（[接收与验证范围](../../../docs/research/2026-10-14-game-wp6-audio.md#制作回流短样本与程序声混合)）

[rail-synth]: https://github.com/dbvv1/Star-Rush-Reborn/blob/a2ca06395c4f8dcf8e260a4a337f37bfc7779e28/assets/impact-audio/candidates/synth-v1/README.md

**把“技术安全参数”和“听后决定参数”分开。** 本例原OGG解码float峰超过1，转PCM前固定乘0.5只给量化留余量，不是响度优化；播放器样本gain `0.15`仍为暂定。听到单件不合材质就换源；尾音拖累节奏才改明确裁切／淡出配方；与发动机／轮胎／音乐互盖时先决定哪些层让位，再调实例增益或混音，而不是盲归一化所有片。每次只改已定位的原因并复验轻／中事件和重复疲劳。

**接收端下一步：** 按[固定版本 README][rail-master]安装依赖，默认构建 Kenney，比较时再显式选择 synth-v1；运行后首次用户手势启音，分别制造轻／中碰撞，在最终混音中听辨识、音量层次和反复擦碰，按结果换候选或改处理／混音参数后重验。历史候选已运行到轻事件，不把该记录当作新默认的听验；仍缺中档实战、可消费声音、最终混音与听后二改，不因此推翻已交出的源件、脚本和运行版本，也不宣称完整链品质通过。

[rail-master]: https://github.com/dbvv1/Star-Rush-Reborn/blob/af569f88309a31c9000965eb879b079ff9955631/README.md
[rail-source]: https://github.com/dbvv1/Star-Rush-Reborn/blob/af569f88309a31c9000965eb879b079ff9955631/assets/impact-audio/README.md
[rail-recipe]: https://github.com/dbvv1/Star-Rush-Reborn/blob/5266703f3302410a994c69ec15345edf11edc455/prepare-impact-audio.py
[rail-player]: https://github.com/dbvv1/Star-Rush-Reborn/blob/5266703f3302410a994c69ec15345edf11edc455/impact-audio.js
[rail-pack]: https://github.com/dbvv1/Star-Rush-Reborn/blob/af569f88309a31c9000965eb879b079ff9955631/build.mjs
[rail-tests]: https://github.com/dbvv1/Star-Rush-Reborn/blob/af569f88309a31c9000965eb879b079ff9955631/tests/impact-audio.mjs
[rail-readme]: https://github.com/dbvv1/Star-Rush-Reborn/blob/5266703f3302410a994c69ec15345edf11edc455/README.md

**🧪 区分同族技能释放时，先改共同源的起音与频谱，不只错开播放时间。** MOBA 的 Q/W 候选沿同一 CC0 布料源和可编辑合成配方：Q 用 3ms 起音、高通纹理与下降音，W 用 14ms 起音、低通纹理与低频上行层；保原调度间隔、去重和暂停／重开合同。A/B 小样使用相同的 25ms Q→W 间隔，只比较素材变化；峰值和 RMS 约束是工程检查，不证明可听辨识改善。

**MOBA Q/W 槽位音效按释放槽位映射，不绑定具体英雄技能语义：**
- **旁置隔离**：运行映射从 `castResolved.slot` 读取 Q/W 释放槽位（同一 W 可为护盾或冲刺，不推断命中），沿 `audio=critical-v1` 开关旁置，默认 baseline 仍只加载原四片且不额外请求衍生音。
- **复用入口**：[源与许可说明](https://github.com/dbvv1/MOBA-Like/blob/3b8275cdf46ec848dfa8a3b4cc8e5ae20595079e/assets/audio/battle/README.md) · [构建配方与 A/B](https://github.com/dbvv1/MOBA-Like/blob/3b8275cdf46ec848dfa8a3b4cc8e5ae20595079e/tools/build-skill-audio.py) · [事件映射](https://github.com/dbvv1/MOBA-Like/blob/3b8275cdf46ec848dfa8a3b4cc8e5ae20595079e/src/audio/battle.ts) · [旁置合入记录](https://github.com/dbvv1/MOBA-Like/blob/d563b78f4f0b68f589421bb57e7d0c3fb1cb45df/docs/side-release-acceptance.md)（仍需在真实团战中试听掩蔽与清晰度后再决定是否转正）。

## 先让声音成为好玩的反馈，再增加素材数量

**✅ 先给核心动作一套可学习的声音语言：起手、落空、命中、格挡、成功各有含义，奖励与危险有不同性格。** 声音不只是确认按钮已按下；起音、力度、尾音和留白要配合动作的重量、节奏与情绪。命中音跟随实际命中结果，不能按下攻击就提前播放；音乐可以等乐句，关键动作反馈不应为等节拍延迟。这是设计建议，需用实际玩法判断是否更舒服。

按下面顺序打磨；完整来源与反例见 [WP6 质量比较](../../../docs/research/2026-10-14-game-wp6-audio.md#十从可播放到可读耐听的游戏反馈)。

1. **先辨识，再丰富。** 保留关键提示的标志性起音；脚步、碰撞等高频声音在同一语义内做有限变体，别把“随机更多”当成质量。Overwatch 开发者公开材料也将角色／威胁辨识与克制的关键声音变化联系起来。
2. **先按当前玩法给重要声音留位置，再加响度。** 已播放却难辨时，先减重复／装饰层，再让音乐／环境按状态让位：密集战斗保敌我动作与危险，攀爬可能更需持续呼吸／接触声，不按响度固定排序。出现明显忽强忽弱、遮掉另一威胁或损失轻重区别就减弱／撤回；确属频段冲突才试局部处理，不默认逐角色动态 EQ。世界声源仍须表达方向和距离，UI／自身确认按玩法选稳定位置。[HARDCORE MECHA 与 Cairn 作者案例](../../../docs/research/2026-10-14-game-wp6-audio.md#混音焦点补研已播放却难辨时让谁退后)支持这些取舍，未证明本项目听感收益。
   **增加声源或改地图后才混乱，先改场景参数，不急着重做资源。** 单件已合格时，比较传播范围、衰减与实例增益；单件语义错误，或场景调参后仍掩盖必要信号，再比较替换资源与混音。[Cogmind 的密度二改](../../../docs/research/2026-10-14-game-wp6-audio.md#声源密度二改先改传播还是重做音频)通过配置调整避免重采样，不能照搬其衰减曲线。

3. **Unity 6.3 LTS 先用原生机制。** [Audio Random Container](https://docs.unity3d.com/6000.3/Documentation/Manual/AudioRandomContainer-UI.html)已有 Shuffle、避免最近重复及音高／音量变化；[AudioMixer](https://docs.unity3d.com/6000.3/Documentation/Manual/AudioMixerInspectors.html)有 Send／Duck Volume。先调这些，再决定是否写额外选择器。玩家音量和状态混音分开控制，避免脚本写入的 exposed 参数锁住快照变化。
4. **Unreal 先分清声源、混音和调度。** 普通播放沿用 Sound Wave／Sound Cue；需要程序化变化时🧪用 MetaSound Source，把共用逻辑放 Patch、同图不同参数做 Preset。Sound Class／Mix 管分类与状态，Submix 管汇总效果，Sound Concurrency 管叠加淘汰；MetaSounds 不包办这些职责。短音必须结束，静音组件仍可能占并发预算；不要为“不断音乐”给全部声源打开 PlayWhenSilent。当前按 UE 5.8 文档核对；MetaSounds 已在 5.4 正式转为 Production Ready，试用评级针对是否值得增加制作复杂度，非认定它仍为 Beta。文档冲突与边界详见 [WP6 引擎对照](../../../docs/research/2026-10-14-game-wp6-audio.md#105-unityunreal同一质量目标不同原生职责)。
5. **让音乐承接情绪，不随状态抖动。** 探索／战斗转换按已设计的乐句安排，瞬间进出战斗先平滑状态；胜负短曲可有明确插入规则。少量循环能成立就不加分层。反复修改模块编排、markers／回调与参数曲线已成瓶颈时，才🧪比较 FMOD／Wwise 与原生维护代价。Fretless 的 FMOD 可视编排依赖专业模块曲目，特殊加载路径仍自建 Unity 实时混音工具；这支持升级制作方式，不证明可省掉源件制作或工程维护。（[制作依据](../../../docs/research/2026-10-14-game-wp6-audio.md#整页收口供给编辑与组织方式分开比较)）
6. **听不到也不丢玩法。** 依 [Xbox XAG 103](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/103)／[105](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/105)，分组音量、单声道选项与关键声音的视觉替代一起设计；方向性警告的替代要保留方向和事件含义，台词字幕不能代替所有声音信息。音乐／音效关闭后仍能理解关键状态。

**把持续状态与瞬态事件分开调，不让每帧更新抹掉事件。** Kart Royale 将漂移蓄力的持续侧链与 boost 包络放在串接的独立增益节点；Claude of Tanks 则显示单资产限额、全局抢占与对白让位是三道不同决策，不能靠压低背景救回已被拒绝的提示。二改先看实际事件是否获准，再验持续层更新时短包络仍完整；这些是可借的接线机制，参数仍须目标混音试听。[固定源码、成本与媒体许可](../../../docs/research/2026-10-14-game-wp6-audio.md#ai-game-mix-ownership)，2026-11-06；仅源码补核，未玩／未听。

**最重要的验收：** 普通音量下能否分清结果、感到节奏、听清危险且不疲劳；再核低音量、普通扬声器、单声道和无声。声音互盖先减重复／装饰层或调整让位；低音量下强声够响却漏弱提示，才🧪用原生混音做可选较窄动态版本，保留轻重与紧张反差，合格默认不必增模式。[Returnal 作者](https://www.asoundeffect.com/returnal-game-audio/)按播放环境推荐动态范围，不把大动态当高质量档；原生边界与反例见 [WP6](../../../docs/research/2026-10-14-game-wp6-audio.md#104-包容性也影响反馈质量)。API 正确不证明听感成立。

## 三类资源分别选三档

商业生产先满足[授权总表](../03-generative-ai-in-games.md#13-授权与商用门槛总表wp1)；新增对象的明确条款见[WP6 授权增量依据](../../../docs/research/2026-10-14-game-wp6-audio.md#七授权总表的增量依据)。免费生成次数不等于免费商用，模型代码开放也不等于声音已经清权。

| 资源 | 质量目标候选（非制作最优排名） | 性价比优先 | 本地／免费 |
|---|---|---|---|
| **SFX** | 👀 付费、非 Beta 的 `eleven_text_to_sound_v2`：独特 Foley 和环境音首试，按单事件导出 | ✅ 合适的 Kenney Interface Sounds 等成套包；🧪 jsfxr 短电子音，缺口才生成 | ✅ jsfxr；👀 Stable Audio 3 Small-SFX 仅在 Community 商业注册、收入和 T5Gemma 条件满足时评估 |
| **音乐** | 👀 `music_v2_5` 与 Suno `v6` 按分段修补／整曲重演绎比较，不按接口数排名；前者先过[Indie 与主体资格](../03-generative-ai-in-games.md#音效音乐与配音同品牌也可能适用不同协议)，后者须合法 Download 且核编辑/Remix 范围 | ✅ 少量授权曲目（按需循环）＋胜负 jingle＋程序调度；独特主题才比较生成路线 | 👀 ACE-Step1.5 官方 turbo；显存与维护预算足够再对照 `acestep-v15-xl-turbo`；无硬件时选合法现成资源 |
| **配音** | 👀 付费、非 Beta 的 `eleven_v4`：固定授权音色与上下文，逐句验收 | 🧪 `eleven_v4_turbo` 或已验收的 `eleven_flash_v2_5` 做大量短句；长旁白保留 Multilingual v2 对照 | 👀 Qwen3-TTS-12Hz-1.7B-CustomVoice＋Tokenizer-12Hz，先用预设音色；文本＋短语音反馈也可作为正式设计 |

旧资产若已合格，不因新型号发布而整批重生。Eleven v4 走 Text to Dialogue API，v4 Turbo 走 Text to Dialogue WebSocket，迁移不能只替换旧 TTS 请求的 model_id；发布时间及版本差异见研究记录。

ACE 官方 XL-turbo 卡要求至少 12GB 显存时配合 offload 和 INT8；其成本不能套用旧 turbo 的低显存说法。Qwen 的 1.7B CustomVoice 支持指令控制和 9 预设音色，0.6B 不能直接继承同等情绪控制承诺。Stable Audio 3 Small-SFX 可 CPU 是作者兼容性声明，不是游戏帧预算测试。

**成本按合格资产计。** 配音按字符、音乐按时长的当前单价集中在[WP6动态表](../../../docs/research/2026-10-14-game-wp6-audio.md#九动态事实表2026-10-14-补核)；另计套餐、税、编辑与废弃，不把生成秒数当合格交付秒数。

Eleven Music 普通计划要求单游戏累计净收入 <US$50万、开发／发行实体及关联方上一财年全部游戏净收入 <US$100万；不符合 Indie 定义的商业游戏须 Enterprise Music（Lite 不覆盖），否则改选合法现成音乐或已清权的本地路线。主体资格与收入计算口径仍以[授权总表](../03-generative-ai-in-games.md#音效音乐与配音同品牌也可能适用不同协议)为准。

Suno 公开年付的 Pro／Premier 分别限 20／60 首下载每月，不能当生成次数；免费档无商用权。本地也计算力、挑选和维护。Eleven Music 若需无损 WAV 或 192kbps MP3，先核主体资格，再按附表 Pro 或更高的合格计划核预算；Starter／Creator 的下载权不满足该格式要求。

👀 已在 Unity 内做少量环境音原型时，可比较 Text to Sound；2026-10-14 已复核 Assistant **2.20.0-pre.2** 的[生成](https://docs.unity3d.com/Packages/com.unity.ai.assistant@2.20/manual/Sound/sound-generate-prompt.html)与[编辑文档](https://docs.unity3d.com/Packages/com.unity.ai.assistant@2.20/manual/Sound/sound-edit.html)，Loop 仍仅重复播放，不保证无缝循环。生产授权及版本前提见 [WP9 §8](../../../docs/research/2026-10-14-game-wp9-engine-handoff.md#8-unity-原生生成器补核原型集成不等于发行管线)，不因版本更新改变成套资源／jsfxr 优先顺序。

## 音效：单事件比整段声音更适合交互

**✅ 拆开脚步、开门、撞击，交给引擎排列。** 把“走近、开门、拔剑、攻击”一次生成成整段，会锁死玩家行为时序。脚本可裁掉静音、有限 EQ/增益、短淡入淡出，配合小幅 pitch/volume 变化和避免立即重复；需要真实材质身份却不匹配、夹带背景音乐、一次命中有两次主撞击应拒收或重新生成。

**单事件不等于单文件。** 可以把多个分支存在一条 WAV，但玩法确认事件后，只播该分支的采样区间。缓存可按文件哈希复用解码结果；“这个事件该播哪一段”必须跟着新版映射表走。让 AI 修改检修站的中断／完成提示时，若已有两条独立短音，保留它们即可；若共用音库，验收应触发这两个互斥结果，而不只是检查 WAV 是否更新。

**可复验的二改：** 用 [TsubuNova v5.1.0](https://github.com/HarukiExplorer/tsubunova/releases/tag/v5.1.0) 的 Unity 导出器，把示例 `thunder-lance` 的 `skill.routes.guard` 从 `guard` 改为 `ground`。两次的 48 kHz 单声道 WAV 均为 611,564 B，SHA-256 相同；但导出包的 `TsubuNovaCueMap.cs` 将格挡从采样帧区间 `[143040,192960)` 改到 `[192960,267360)`，两段都非静音。[Unity 播放代码](https://github.com/HarukiExplorer/tsubunova/blob/v5.1.0/unity/TsubuNovaSkillPool.cs)只取指定起点和长度，不靠下一帧及时停声。云端实测到 CPU 导出与映射，未在引擎试听；[上游清单](https://github.com/HarukiExplorer/tsubunova/blob/v5.1.0/web/SOUND-CREDITS.md)列原始现场录音为 CC0、编辑和渲染代码为 MIT，不涵盖另行导入的声音（2026-12-27）。

**新增风格化状态，先分“固定含义”与“随机去重复”。** 合格声源可按状态选择固定变体，再在同一含义内少量变化；不要让随机音高决定本应稳定的提示。Pixel Wheels 为冰面滑行复用既有轮胎循环并固定变调，该次提交未改音频文件，代码进入已发布版本。它支持比较程序变体这条路线，不证明真实材质可任意互换或总成本更低；仍难辨、破坏声音性格时换许可素材／生成补缺。许可链、反例与验证边界见 [WP6 状态变体](../../../docs/research/2026-10-14-game-wp6-audio.md#状态变体补研固定含义与随机去重复分开)。

**二改要大范围改速时，先选“改事件间隔”还是“改音高／音色”。** 有合格短音的机械撞击可按动作阶段重排，持续底声另管；连续发动机声可用兼容的怠速／行驶层随速度混合，再有限变调。[Factorio 的改造](https://factorio.com/blog/post/fff-396)及发布配置支持这一分工，不要求所有速度变化都拆层：固定低速且已合格的单循环、刻意用音高表达转速时可保留简单方案。短音须先可用，停机、改配方与切换预览还要防误触发，详见 [WP6 §3.5](../../../docs/research/2026-10-14-game-wp6-audio.md#35-机器改速改触发间隔还是改声音本身)。

jsfxr 适合 UI、奖励、伤害和街机电子音，不替代全部真实 Foley。第二次要求“保留辨识感、只缩短尾音”，改包络而非重新随机生成：固定源码的 mutate 会改多参数、包络参数与时长不是线性关系，噪声还调用 Math.random。保存参数不保证位级复现，应同时保存最终 WAV；需要确定性噪声时另行控制 PRNG 并验证。

SFX v2 接口当前允许 0.5–30 秒及 loop 参数；能力页与接口的最小时长口径不同，接入按实际 API 约束。官方能力页只对非循环效果列 48kHz WAV，不能把 loop 选项当作所有格式的无缝保证。裁切和 crossfade 只能减少接缝，不能修正错误的事件语义。

### 定位物体与铺满空间：先选声源表达

**✅ 要辨方向的单个物体，先比较无烘入混响的单声道核心。** 既有立体声适配后合格就不重生；环境底声、音乐或有意表现宽度的声源不一律转mono，可保留立体声或比较定位核心与宽度层。

下混损失必要内容、或原录音的空间感不合新场景时换合适素材，不把spread／归一化当去混响或相位修复。宽度层削弱方向就减弱／撤回；引擎和插件各核输入契约。Unity／UE差异、求和反例与RoboRaid制作经验见 [声源取舍](../../../docs/research/2026-10-14-game-wp6-audio.md#声源补研定位与宽度分开)。

## 音乐：先定出场密度，再定循环和状态切换

**👀 固定预告／过场才比较视频配乐生成。** Instant Soundtracks 可分开音乐与 SFX，但不承诺逐事件干声或无缝循环；玩法音效仍按事件交付，别让视频时间线锁死交互。[接口、格式合同冲突与成本边界](../../../docs/research/2026-10-14-game-wp6-audio.md#27-p9接入选择效果烘入与固定视频)另核，三档型号顺序不变。

**✅ 长时间探索／建造，先选音乐是否持续在场，不先用更多循环层填满时间。** 可比较曲目间留白与持续配乐：C418明确为避免反复播放烦扰而要求间隔；后来的Minecraft又允许玩家调整音乐频率。已有合格曲目可先改出场密度，留白导致空洞、丢失节奏或必要情绪时缩短间隔／恢复连续；这不是静音必然更好或省制作的证明。见[出场密度与版本边界](../../../docs/research/2026-10-14-game-wp6-audio.md#音乐出场密度补研先改间隔还是增加曲目)。

**需要持续配乐／状态响应时，再定探索、战斗、胜负等状态、乐句长度和切换点。** 少量可循环 BGM 配独立 jingle 可先比较；需要连续强度变化时，才增加同长度、同节拍、同调性和同起点的分层。分离 API 产生的 stem 需查串音和混响，不等于拿到了原生独立录音轨。

**把循环点作为曲目的交付数据，不从文件头尾猜。** 赛道／关卡用稳定键绑定音频和 `loopStart`／`loopEnd`，标题曲另配；生成或二改某一曲不必改赛道逻辑。[Turbo Tails 的交付页](https://turbo-tails.vercel.app/) 现有源码按赛道查表，解码后把循环点赋给缓冲声源。先用 `ffprobe -v error -show_entries format=duration -of csv=p=0 track.mp3` 粗筛时间范围，再核对运行解码时长和循环接缝；文件标作 loop 或时长通过都不等于听不出接缝。仅核交付源码，未试听。

**新增强度状态，先核整套资源是否真的供得出对应版本。** 原曲已满足表达时可保留原曲与独立提示；强度变化本身重要时，比较已有相容普通／快版及各自循环点，承担多版本存储、调度与后续修改。不要默认程序变速能补齐缺版，无损音频也不等于可重编配工程；必须人工改编才成立时，换完整许可资源或收窄音乐状态。[SuperTuxKart 的成对供给、接入修订与回退撤除](../../../docs/research/2026-10-14-game-wp6-audio.md#成套配乐二改普通曲不自动供应强度版本)支持这项选择，但未证明其替换旧曲的制作动因或零手修创作闭环。

**✅ 先定音乐跟随什么，再选切换时机。** 战斗强度需及时变化且已有对齐版本，可借 [FTL 作曲者所述](https://www.kgou.org/2013-10-06/composing-game-soundtracks-that-move-faster-than-light)的同步播放、交叉淡化；无兼容层则保留完整片段与明确转场。远程查看或区域边缘频繁往返时，按玩法选择角色处境或当前关注区域，再考虑等状态稳定／合适乐句才切。Factorio 的[历史选项及使用者回执](https://forums.factorio.com/119140)说明即时跟随视图也可能打断音乐，不支持一律跟随角色坐标。节拍对齐不保证和声相容，延后切换也可能滞后于处境；取消过期请求、暂停恢复与二改验收见 [WP6 音乐切换补研](../../../docs/research/2026-10-14-game-wp6-audio.md#音乐切换补研精确播放之前先选状态与时机)。

**🧪 声音要把模拟事件组织成音乐时，先选“只跟随玩法”还是“允许共同调度”。** 不缺曲目却缺整体节律，继续补循环未必解决：Mini Metro 曾为此改乘客生成、上下车时序，音频参数也会改变模拟。只有这种相互约束确属目标体验、且允许改规则与重验平衡时才考虑；否则保持玩法时序，音乐按状态／密度响应，不强求每件事都落拍。代价包括事件队列、改速与暂停、性能和关卡平衡，不只是合成音色；关键命中／危险反馈仍不得为音乐延迟。作者后来在 Mini Motorways 收紧了这类耦合，不能把“更同步”当普遍更好。[同作品改造、公开参数及撤回依据](../../../docs/research/2026-10-14-game-wp6-audio.md#音乐与模拟补研共同调度不是免费音效层)。

Unity 的[PlayScheduled](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/AudioSource.PlayScheduled.html)基于 dspTime 安排开播、支持预缓冲；[TransitionToSnapshots](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Audio.AudioMixer.TransitionToSnapshots.html)做混音状态过渡。Unreal 对应先用 [Quartz](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-quartz-in-unreal-engine) 的 Clock／Play Quantized 提前安排拍点。两者都不会替你找正确乐句；Update／Tick 中提前提交调度可以，等到拍点才发普通 Play 不等价，混音淡变也不自动对齐节拍。采样级音频调度不使游戏线程回调、输入判定或设备输出变成零延迟。

**✅ 给已认可探索曲增加战斗状态，先问“原录音不变”还是“主题可重新演绎”。** 前者先用合法配套版本／兼容分轨，缺源则保完整片段加独立提示；Music v2.5 的参考是风格引导的新作品，不能当给原曲无损加乐器。允许重演绎时，再比较其参考／局部编辑、Suno v6 编辑与 YuE2 的符号控制研究路线；YuE2 乐谱内容控制与保留的作者结果不保证原音色、波形或无缝循环。独立 MuseCPEval 显示结构／和声保留与拍点保持可以分离，因此反复跨状态仍有节拍漂移就撤回新版本，不用平均音乐分放行。（[当前代比较与独立边界](../../../docs/research/2026-10-14-game-wp6-audio.md#整页收口供给编辑与组织方式分开比较)）

**👀 已有合法乐谱／MIDI，才增加“改谱后固定渲染”的二改路线。** 明确音符与速度，固定 SoundFont 与渲染设置，改段落或配器，比重新生成整段录音更直接表达修改目标；yovoice v0.4.1 的 score／分轨工作流是未试用候选，已有 MIDI 离线渲染需求可对照 FluidSynth 2.5.4。WAV 成品不是可编辑乐谱，AI 能改结构不代表旋律发展成立，仍由人判断作曲与连续听感。（[源码比较与接收条件](../../../docs/research/2026-10-14-game-wp6-audio.md#谱源二改候选固定渲染还是重演绎)）

yovoice 接收专用谱JSON／MIDI，但导入MIDI只取首个速度与开头拍号，不保留CC（如踏板）或弯音；需保这些表达时先保原MIDI，比较直接MIDI渲染，不把格式转换当无损。（固定源码；[导入边界](../../../docs/research/2026-10-14-game-wp6-audio.md#谱源二改候选固定渲染还是重演绎)）

```mermaid
flowchart LR
  A["同主题二改"] --> B{"保留目标与可用源件"}
  B -->|须保原录音| C["保母版与兼容分轨"]
  B -->|已有合法谱源| D["先核导入损失再改谱渲染"]
  B -->|允许重新演绎| E["参考或符号控制生成"]
  C --> F["听验状态衔接后接入"]
  D --> F
  E --> F
```

导入前保留母版，需要循环时记录精确循环采样点；首尾波形检查只能筛 click，仍要听乐句是否完整、尾音是否被切、重复是否突兀。第二版“战斗更密、16 小节改 8 小节”优先改已有层与段落；生成缺口才用 Music inpainting 或 ACE repaint。ACE turbo 有局部 repaint，但 extract/lego/complete 在固定版本只列于 base，不能用“ACE 支持”笼统推给 turbo。局部编辑不保证未改区间位级不变，仍须试听衔接。

### 保留探索录音、新增战斗声部：先选路线，再做可回改候选

**✅ 默认仍是先找成套许可曲／兼容分轨；只有原探索录音必须保留、又确实没有兼容战斗版时，才把“以旧轨为上下文生成独立声部”当作条件首试。** 已有合法 MIDI／谱源时保源改谱是另一条路；从成曲拆 stem 只分离已有内容；时间段替换只改选定区间；独立生成部件是从文字另做声部；允许重演绎时才是参考生成的新作品。这些路线输入输出不同，不能互相替代；也不能用“有编辑接口”推出音乐相容、零串音或完整作者工程。（[WP6 源码与替代路线](../../../docs/research/2026-10-14-game-wp6-audio.md#音乐增轨生产上下文-lego同长导出与二改边界)）

| 路线 | 输入 → 输出 | 保原录音 | 新增声部 | 主要边界 |
|---|---|---|---|---|
| 成套许可曲／分轨 | 许可曲目或成对版本 → 现成完整片段 | ✅ | 只换现成版本 | 仍是默认；缺兼容版本才换路线 |
| 保源改谱 | 合法 MIDI／专用谱 + SoundFont → 固定渲染音频 | ✅ 有原录音另存；保谱源 | ✅ 可明确改声部 | 导入可能丢速度／拍号／CC／弯音；WAV 不是谱 |
| 上下文增轨（lego） | 选中旧轨片段（≤600 秒，无效果、峰归一化）+ 轨道类别／描述 → 2–4 个独立候选 WAV | ✅ 旧轨不自动静音 | ✅ 条件成功 | 需 base 模型；候选可能复制上下文；相容／串音未验 |
| 时间段替换 | 原曲 + 起止 + 提示 → 区间重生成、区间外保留 | 声称保留 | ❌ 不产出独立新声部 | 不证明区间外位级不变；inpainting 不自动加乐器 |
| 拆 stem | 成曲 → ZIP 分轨 | ✅ 原曲另存 | ❌ 只分离已有 | 只受已有内容限制；串音／混响／相位另验 |
| 独立生成部件 | 文字／标签 → 新声部或整曲 | ❌ 另做 | ✅ | 需自己对齐 BPM／调性／乐句；独立渲染不保证贴合 |
| 音频重演绎 | 参考曲／风格提示 → 新作品 | ❌ 波形另做 | ✅ 可整曲重做 | 不是给原曲无损加乐器；主题／音色／波形不保证 |

Eleven 的 inpainting 当前用整曲时间范围与 composition plan（`music_v2`／`music_v2_5`），拆 stem 返回 ZIP 分轨且不新增乐器；Stable Audio 3 的独立部件是逐次独立渲染，需另对齐 BPM／调性，且不产生可理解人声。具体字段、版本与限制见 WP6。

**输入与起点。** 需要一条已验收的探索曲录音（母版 + 来源／许可）、BPM／调性／拍号／乐句边界／循环采样点、新增层职责（12 类轨道之一 + 一句描述），以及游戏现有音乐状态入口。默认起点是许可曲／分轨；确需保留原录音时，条件起点是 Remiqora 0.3.0 + ACE-Step base（固定源码与许可见 WP6）。

```mermaid
flowchart LR
  A["母版与权利"] --> B["定 BPM／调性／拍号／乐句／循环"]
  B --> C["限定战斗层职责与轨道类别"]
  C --> D["旧轨为上下文生成 2–4 个候选 WAV"]
  D --> E["同旧轨试听与峰值检查"]
  E -->|留一个| F["保存作者工程与派生文件"]
  E -->|都不合| C
  F --> G["接已有音乐状态"]
  G --> H["二改：参数或重新候选"]
  H --> E
```

1. **固化源件与可回改源。** 先存母版（WAV／FLAC、采样率、位深、来源与许可），剪辑不覆盖源文件；原探索曲若有原 DAW 工程／谱源，单独留档，不把 Remiqora 派生工程当原曲源。Remiqora 的 clip 编辑是非破坏性的，但项目**没有自动保存**，必须显式 Save，关闭未保存页面会警告；安装时选的模型／项目目录之后不能移动（数据库存绝对路径）。第三方录音的输入权利另核，模型训练数据声明不等于你的素材清权。
2. **定拍点、调性、乐句和循环。** 项目 BPM 要手动核对：自动检测只读开头 30 秒，是简单检测器，复杂材料可能错。调性可选 24 个 key，留空则不传；**arranger 请求固定 4/4**，非 4/4 要先决定改段落或换工具。循环区用时间标尺设，上下文最长 600 秒；lego 可用整曲或循环区，结果放在同一区域起点。
3. **限定新增层职责。** 从 drums／bass／guitar／keyboard／synth／strings／brass／woodwinds／percussion／fx／vocals／backing_vocals 选一类，描述写“补什么、别盖什么”。旧轨仍是主体，新层只承担战斗进入、强度或收尾需要的增量，不做整曲重生成。
4. **候选生产与输入契约。** lego 需要 ACE-Step **base**（约 4.8 GB；turbo 不支持，源码按 `supported_task_types` 过滤，XL base 约 20 GB 需 16 GB+ 显存），单次生成 2–4 个变体各落独立轨且**旧轨不会自动静音**。送入模型的上下文含轨音量、淡入淡出与 warp（跳过 muted／MIDI clip），但**不含效果器、忽略 mute／solo 并峰值归一化到 0.9**；源码用阈值 `0.3` 的 Pearson 相关启发式筛除高相关“重渲染复制”（约 `0.75–0.96`），上游 ACE-Step `#1088` 亦曾记录 lego 不加乐器的已知边界，故筛选提示不能替代试听。
5. **同旧轨听选与峰值。** 在 Remiqora 里逐个 mute／solo 候选，和原轨一起播（lego 从区域起点播）；先听是否真的补缺、是否盖住原轨旋律或危险提示，再看峰值和动态余量。不要用相关分数、波形或“有 2–4 个候选”代替试听；只留一个进入编配，其余留库跟踪，丢弃的候选在下一次保存时清理。
6. **分存作者工程与 DAW 派生件。** 真正的作者工程保存在 Remiqora 服务端目录（候选 WAV 仅支持音频剪辑、淡化与 warp，不含可逐音符重编配的 MIDI）。移交 Reaper／Bitwig／Studio One／Cubase 时导出 `stems + .RPP` 或 `.dawproject`：各轨从 `0:00` 同长对齐，**轨音量／pan／效果已烘入 WAV 且不带效果链、自动化或原始 MIDI**；导入目标 DAW 后须复核延迟补偿起点与循环接缝，首版与二改分目录归档、不覆写母版。
7. **按已有音乐状态接入。** 沿用本页已有的出场密度与切换默认（FTL 交叉淡化、SuperTuxKart 成对版本、稳定窗口），不另开一套：探索曲按原逻辑继续，战斗层作为独立 clip／lane 在进入时淡入、退出时淡出或按乐句切；脚本只引用逻辑 ID 和映射表，不写死文件名。切点落在乐句边界，过期请求取消，关键反馈不等拍点；复验旧轨未停、重叠峰值、循环相位和暂停恢复。
8. **二改：先分参数，再决定是否重抽。** 可参数化的是战斗层音量／pan／EQ／压缩／淡入淡出、clip 裁到 8 小节、循环区、保留哪个候选、状态阈值／交叉时长、哪层在哪个状态发声。必须重新候选并试听的是换轨道类别或角色、换上下文轨或段落、改调性／BPM／拍号、需要现有候选裁不出的新进入／收尾素材，以及要改原录音本身（本路线前提是不改原录音）。16→8 小节若只是缩短战斗层，按乐句边界裁切加短淡出即可；若要求重新生成 8 小节版本，重跑 lego／repaint 并重新试听。**不要声称导出边界自动落在拍点**：区域以秒为单位，循环点要自己核采样。

**采用条件与成本。** Remiqora 0.3.0 是预发布（作者声明会有破坏性变更、bug 和粗糙处；安装包未签名，Windows SmartScreen／macOS Gatekeeper 会拦）；首次安装约 18GB，lego 另需 base 约 4.8GB，XL base 约 20GB，全装约 60GB；Windows 需 RTX 20 系以上与 580+ 驱动，作者在 RTX 4080 16GB 上测过，macOS 走 Apple Silicon；本地运行、无内置认证，只放可信网络。补丁维护另计：ACE-Step 固定在 `ca1e85f` 打取消任务等小补丁，audio.cpp 的 `dev` 分支会漂移，安装脚本的 pin 已经需要过一次 bump。

**本地音乐工作台许可链须按“外壳代码／模型权重／输入录音／导出成品”四层单核：**
- **Remiqora 与 ACE-Step**：Remiqora 与 ACE-Step 代码均为 MIT，已核实的 turbo／XL-turbo 模型卡允许商用输出；lego 所用的 base／XL base 权重在发行前须逐 checkpoint 复核模型卡。
- **混装模型排雷**：YuE2-3B 权重为 **CC BY-NC 4.0（严禁商用）**，`audio.cpp` 的 Apache-2.0 仅覆盖推理代码；0.4.2 新增的 Stable Audio 3 受 Community License（须注册且年营收 `< $1M`）约束，输入参考录音的版权亦须独立清权。

**验证边界**：源码与官方说明仅确认独立候选生成、同长导出与旧轨保留机制；音乐相容性、串音、候选接受率与最终混音须在目标工程试听验收。

## 配音：能使用旧声音，不等于以后还能补录

**✅ 需定位、跨场景复用的游戏台词默认保留干声母版，混响／距离留给引擎；固定广播才比较烘入效果。** Eleven 新增效果不加请求费，但不能因此丢弃干声；换场景或补句不合时退回引擎处理。其立体声效果还拒绝部分 PCM 等输出，见[接入限制](../../../docs/research/2026-10-14-game-wp6-audio.md#27-p9接入选择效果烘入与固定视频)。

**文本已承担完整信息时，先判是否需要可理解的配音。** 风格允许拟声对白，可比较纯文本、已合格的许可短音／程序音色与完整配音；把角色声源和停顿、情绪、收尾分开，改句长先改节奏，不默认重生整句。现成随机播放已足够就停，具体收尾或转换受限才补结构。[Celeste 与 Springbound 的制作取舍](../../../docs/research/2026-10-14-game-wp6-audio.md#拟声对白补研声源与讲话节奏分别修改)支持这种拆分，但两例均含人工制作，不能据此承诺零手修达到同等质量。缺少合格拟声源或声音干扰阅读时退回纯文本／有限提示；必须通过语音听懂内容或依赖台词表演时走配音路线。不把提示音自动当角色表演。

**✅ 台词 ID 稳定，但生成和验收单位按表演连续性决定。** 独立战斗喊话／提示可只换一句；连续对白先替换改动句并连同前后句试听，接不上时重做最短完整表演段，不能因文本只改一词就承诺只需修一词，也不默认全角色换版。文本、角色、语言、发音表、生成参数与最终音频一起保存。

**固定动作或镜头时窗时，先选“改文本／时序”还是“要求配音适配”，再生成。** 新音频通过后重算字幕／口型与后续触发点；不要让旧秒数继续驱动新句，或靠统一加速硬塞进去。Eleven 的请求上下文是有模型和保留条件的辅助，不能当长期补录保证；Qwen CustomVoice 的固定 speaker 与生成参数也不是局部波形编辑接口。独立源码与服务边界见 [WP6 §3.4](../../../docs/research/2026-10-14-game-wp6-audio.md#34-改一句的最小单位不一定是一句)。ASR 与时长检查不能替代前后句连续表演验收。

**当前强模型也按目标语言、改文正确、角色身份和邻句表演分别接收。** Eleven v4 的近期同句盲评支持把它列为表演候选，但不是连续补句比较；独立 SpeechEditBench 中改文分数不含身份保留保证，且不同语言差异明显。只改字可评估专用编辑，表演本身要改则比较带上下文重生；ASR 正确却换了角色感或接不上邻句，仍退回最短完整表演段，不以高分自动升级。（[近期证据范围](../../../docs/research/2026-10-14-game-wp6-audio.md#整页收口供给编辑与组织方式分开比较)）

**口型先查角色资源，再随改句重算。** 已有嘴形／面部绑定时按[动画专题的对白二改](animation.md#对白改句先有可用的脸再选口型求解器)选求解器；新声音与新口型成对通过后替换，原眼神／头部层只在语义和时机仍合适时保留。

将基础服务许可、剧本权利、本人/表演者声音授权和具体音色条款分别核查；授权要覆盖拟用的角色、语言、商业媒体与后续生成范围。使用预设音色也不能冒充真人背书，Apache/MIT 不授他人的声音权。

Eleven Voice Library 无通知期音色可立即撤下，有通知期最长两年；已合法导出的商用资产与未来可继续调用同 voice_id 是两件事。长期角色优先明确通知期或连续性安排，并保留音频。[附加条款 §8](https://elevenlabs.io/vla) 仍允许平台随时移除音色、可不通知；通知期不是服务可用性保证，缓存也不解决尚未创作的 DLC 台词。

Fortnite 实际部署过 Flash v2.5 实时 Darth Vader 语音，Epic 公开说明遗产管理方参与；SAG-AFTRA 仍就劳动协商提出争议。它证明实际采用，不证明单人项目成本、v4 质量或声音权利只需一纸同意。情绪主导的关键剧情若反复重生仍不成立，应缩小配音范围或换方案。

<a id="wwise-2026-mcp-layered-foley-and-beat-sync-music"></a>

## 2026 中间件 AI 联调（Wwise 2026.1.3+ MCP）、三层复合拟音（Foley）与节拍量化交互配乐

**✅ 游戏音效与配乐的「大作高级感」不靠抽更长的 AI 整段音频，而靠「拆层重组 + 防机关枪复读随机池 + 小节节拍量化过门 + 侧链闪避（Sidechain Ducking）」。** 2026 年下半年音频工具链最重要的工程突破是 **[Audiokinetic Wwise 2026.1.3 正式内置官方 MCP Server](https://www.audiokinetic.com/en/community/blog/introducing-audiokinetic-wwise-mcp/)**，使 Coding Agent 第一次能够跨越「音频工程」与「游戏引擎」双端自动完成事件架构接线。

### 一、2026 四大游戏音频底座与 AI 自动化接入横评

音频中间件一旦中途更换几乎等同重写全工程事件点（[2026 UE5 音频中间件对比](https://www.strayspark.studio/blog/wwise-fmod-metasounds-audio-middleware-comparison)），立项期应按团队规模与自动化入口一次定型：

| 方案 | 最优适用场景 | AI Coding / MCP 自动化深度（2026-12 核实） | 商用门槛与红线 |
|---|---|---|---|
| **Wwise `2026.1.3+` / `2026.1.5`** | 3A／中大型多平台项目、复杂重型战斗混音与空间声学 | **官方内置 MCP Server**（底层桥接 WAAPI，监听本机 `127.0.0.1:8099/mcp`）；可与 Unreal MCP 双连，一条指令建齐 Bus、Switch/Random Container、RTPC、Event、SoundBank 与 `AkComponent` | 独立小预算免费档有资产数／预算上限，超限按商用授权计费；MCP 端口仅限本机回环开放 |
| **FMOD Studio** | 独游／中型动作与叙事精品，直观时间轴与参数表 | 暂无官方内置 MCP，主要通过 Agent 编写 FMOD Studio JavaScript 脚本批量建 Event／导 GUID 表并在 C#／C++ 侧生成强类型包装类 | 满足独立营收门槛下具备免费独立许可（须按发行年度核对最新营收上限与署名要求） |
| **UE5 MetaSounds** | 纯 Unreal 5.8 项目、强程序化合成音／武器机械分层 | 可通过 Unreal 5.8 实验性 MCP 或 Editor Python 批量装配节点参数与 `USoundSubmix` 动态侧链压缩，零第三方授权包袱 | 随引擎许可证内置，跨引擎（Unity／Web）不可迁移 |
| **WebAudio 总线＋分轨引擎** | Web 3D／轻量跨端独立游戏 | Agent 可 100% 用 TypeScript 直接掌控 `AudioContext` 采样级时钟（`currentTime`）、双二阶滤波器与压缩器，零黑盒二进制 | 浏览器自动播放策略要求首次用户手势解锁 `AudioContext.resume()` |

在 Codex CLI（`~/.codex/config.toml`）中接入官方 [Wwise 2026.1.5 MCP 文档](https://www.audiokinetic.com/en/public-library/2026.1.5_9357/?source=Help&id=wwise_mcp) 的最小配置如下（仅绑定本机回环）：

```toml
[mcp_servers.wwise]
url = "http://127.0.0.1:8099/mcp"
```

```mermaid
flowchart LR
  AG["Claude Code / Codex\n双 MCP 协同会话"] -->|"127.0.0.1:8099/mcp (WAAPI)"| WW["Wwise 2026.1.3+ 工程\n建 Bus / Random Container / RTPC / SoundBank"]
  AG -->|"Unreal MCP / Editor Python"| UE["UE 5.8 运行时接线\n挂载 AkComponent / PhysicalMaterial 表面映射"]
  WW -->|"导出确定性 GUID / SoundBank"| GATE["离线门禁校验\nebur128 响度 + 事件无悬空引用回归"]
  UE --> GATE
```

**Wwise `2026.1.3+` MCP 到引擎发声的四步闭环验收清单**（「未验证」：本仓无头 Linux 门禁未安装商业 Wwise Authoring 2026.1.3+ 桌面端与 UE 5.8 Wwise 插件，音频工作站接入时须按以下四步实跑核验）：
1. 启动本机 Wwise Authoring 并开启 WAAPI／MCP 监听后，探测 `http://127.0.0.1:8099/mcp` 工具列表返回非空且工程处于已加载态；
2. 通过 MCP 创建含 4 个微变体样本的 `Random Container`（启用 `Shuffle` 无放回模式与 Pitch Randomizer `±150 cents`）及对应 `Play_Footstep_Surface` Event；
3. 生成目标平台 SoundBank，离线校验导出的 `SoundbanksInfo.json` 中该 Event GUID、媒体 `.wem` 引用完整且 `ffmpeg ebur128` 真峰值 `<= -1.0 dBTP`；
4. 在引擎测试关卡调用 `PostEvent("Play_Footstep_Surface")` 并抓取 Profiler Capture Log，确认连续 8 次触发无 Error 且无相邻重复样本。

### 二、消灭「机关枪复读感」与「切歌撕裂感」的运行时核心实现

无论使用中间件还是原生 WebAudio，以下三条听觉物理约束决定了玩家听到的是「精致反馈」还是「噪音轰炸」：

1. **三层复合拟音（3-Layer Composite Foley）**：任何高频动作音（开火、挥刀、脚步）拆为 **`0–15ms` 瞬态脆响（Transient，保操作跟手感）+ 物理材质主体（Body，按脚下或受击面 `concrete/metal/dirt` 切换）+ 空间机械尾音（Tail，按室内外混响或距离衰减）**；同层至少准备 `4` 个微变体短样本，用**禁连抽洗牌袋（Non-Repeating Shuffle Bag）**配合 `±1.5` 半音（播放速率 `0.917–1.090`）与 `±1.8 dB` 随机微扰，彻底消灭单样本连续触发的「哒哒哒机关枪假音」。
2. **纵向分轨（Vertical Stems）＋横向节拍量化（Beat-Quantized Transition）**：同一首战斗曲拆成同 BPM、严格零点对齐的 `AmbientPad`（常驻探索）、`TensionPerc`（接敌预警）与 `CombatLead`（高潮主奏）三轨同步静音领跑；状态切换**对齐到下一拍边界**（如 `124 BPM` 下等待 `0–0.484s`）启动两拍平滑推子渐变，并施加**双级非对称脱战迟滞（威胁升温在下一拍立即切入；跌破战斗阈值需持续 `2.0s` 才降至警戒，彻底无威胁满 `4.5s` 才退回探索）**，防止临界拉扯时音乐反复抽搐。
3. **主次瞬态侧链让位（Sidechain Ducking）**：重击命中、角色受击警报或关键语音触发瞬间，在 `15ms` 内把配乐总线压低 `5.5 dB` 并在 `320ms` 内指数恢复，降低战斗配乐对关键战术提示的掩蔽风险（「未验证」：固定衰减分贝的最终可闻性仍取决于提示音与配乐的相对电平、频谱分布及目标回放硬件，须在实机扬声器／耳机混音验收时复核）。

下面是一套零外部依赖、可直接用于 Web 游戏或作为引擎音频控制器参考的 TypeScript 实现：

```typescript
// interactive_audio_director.ts —— Fisher-Yates 无放回洗牌袋三层拟音 + 同步起播节拍量化分轨配乐 + 瞬态侧链让位
export type SurfaceKind = "concrete" | "metal" | "dirt";
export type CombatMusicState = "explore" | "alert" | "combat";

// 严格无放回洗牌袋：容量 N 的样本池每轮必须播完所有 N 个变体才重新洗牌，且跨轮次边界绝不连撞同一索引
export class FisherYatesShuffleBag {
  private deck: number[] = [];
  private lastPicked = -1;
  private lastCount = 0;

  pickIndex(count: number): number {
    const n = Math.floor(count);
    if (!Number.isFinite(n) || n <= 1) {
      this.deck = [];
      this.lastCount = n === 1 ? 1 : 0;
      this.lastPicked = n === 1 ? 0 : -1;
      return 0;
    }
    if (n !== this.lastCount) {
      this.deck = [];
      if (this.lastPicked >= n) this.lastPicked = -1;
      this.lastCount = n;
    }
    if (this.deck.length === 0) {
      this.deck = Array.from({ length: n }, (_, i) => i);
      for (let i = n - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [this.deck[i], this.deck[j]] = [this.deck[j], this.deck[i]];
      }
      if (this.deck[this.deck.length - 1] === this.lastPicked) {
        const swapIdx = Math.floor(Math.random() * (n - 1));
        const top = this.deck.length - 1;
        [this.deck[top], this.deck[swapIdx]] = [this.deck[swapIdx], this.deck[top]];
      }
    }
    const picked = this.deck.pop()!;
    this.lastPicked = picked;
    return picked;
  }
}

export class InteractiveAudioDirector {
  private readonly ctx: AudioContext;
  private readonly musicBus: GainNode;
  private readonly sfxBus: GainNode;
  private readonly stemGains: Record<"pad" | "perc" | "lead", GainNode>;
  private readonly bags = new Map<string, FisherYatesShuffleBag>();
  private readonly bpm: number;
  private effectiveBeatSec: number;
  private musicStartTime: number | null = null;
  private activeStems: AudioBufferSourceNode[] = [];
  private desiredState: CombatMusicState = "explore";
  private lastUpdateAtSec: number | null = null;
  private wasBelowCombat = false;
  private wasBelowAlert = false;
  private belowCombatSec = 0;
  private belowAlertSec = 0;
  private stemTimelines: Record<"pad" | "perc" | "lead", Array<{ t: number; v: number }>> = {
    pad: [{ t: 0, v: 0.85 }],
    perc: [{ t: 0, v: 0.0 }],
    lead: [{ t: 0, v: 0.0 }],
  };

  constructor(ctx: AudioContext, bpm = 124) {
    if (!Number.isFinite(bpm) || bpm < 20 || bpm > 300) throw new Error(`BPM must be within [20, 300], got ${bpm}`);
    this.ctx = ctx;
    this.bpm = bpm;
    this.effectiveBeatSec = 60 / bpm;
    this.musicBus = ctx.createGain();
    this.sfxBus = ctx.createGain();
    this.musicBus.connect(ctx.destination);
    this.sfxBus.connect(ctx.destination);

    this.stemGains = {
      pad: ctx.createGain(),
      perc: ctx.createGain(),
      lead: ctx.createGain(),
    };
    this.stemGains.pad.gain.value = 0.85;
    this.stemGains.perc.gain.value = 0.0;
    this.stemGains.lead.gain.value = 0.0;
    for (const g of Object.values(this.stemGains)) g.connect(this.musicBus);
  }

  private sampleStemGainAt(key: "pad" | "perc" | "lead", tSec: number): number {
    const pts = this.stemTimelines[key];
    if (pts.length === 0) return 0;
    if (tSec <= pts[0].t) return pts[0].v;
    for (let i = 1; i < pts.length; i++) {
      if (tSec <= pts[i].t) {
        const dt = pts[i].t - pts[i - 1].t;
        return dt <= 1e-9 ? pts[i].v : pts[i - 1].v + (pts[i].v - pts[i - 1].v) * ((tSec - pts[i - 1].t) / dt);
      }
    }
    return pts[pts.length - 1].v;
  }

  // 同采样起点同步启动三轨循环分轨，清空分轨与总线的旧自动化并重置状态机，确保重启后严格对齐新相位零点
  startMusicStems(stems: Record<"pad" | "perc" | "lead", AudioBuffer>): void {
    const nominalBeatSec = 60 / this.bpm;
    const refBuf = stems.pad;
    if (
      !Number.isFinite(refBuf.sampleRate) ||
      refBuf.sampleRate < 8000 ||
      refBuf.sampleRate > 384000 ||
      refBuf.length <= 0 ||
      stems.perc.sampleRate !== refBuf.sampleRate ||
      stems.lead.sampleRate !== refBuf.sampleRate ||
      stems.perc.length !== refBuf.length ||
      stems.lead.length !== refBuf.length
    ) {
      throw new Error("All vertical stems must be non-empty and share identical positive sampleRate and frame length");
    }
    const exactDurSec = refBuf.length / refBuf.sampleRate;
    const loopBeats = Math.round(exactDurSec / nominalBeatSec);
    if (loopBeats < 1 || Math.abs(exactDurSec - loopBeats * nominalBeatSec) > Math.max(1e-3, 1 / refBuf.sampleRate)) {
      throw new Error(`Stem duration (${exactDurSec.toFixed(4)}s) must align to an integer number of beats (${nominalBeatSec.toFixed(4)}s)`);
    }
    this.effectiveBeatSec = exactDurSec / loopBeats;
    for (const old of this.activeStems) {
      try { old.stop(); } catch { /* ignore already stopped */ }
    }
    this.activeStems = [];
    const now = this.ctx.currentTime;
    const startAt = now + 0.04;
    this.musicStartTime = startAt;
    this.desiredState = "explore";
    this.lastUpdateAtSec = null;
    this.wasBelowCombat = false;
    this.wasBelowAlert = false;
    this.belowCombatSec = 0;
    this.belowAlertSec = 0;
    this.musicBus.gain.cancelScheduledValues(now);
    this.musicBus.gain.setValueAtTime(1.0, now);
    const initGains: Record<"pad" | "perc" | "lead", number> = { pad: 0.85, perc: 0.0, lead: 0.0 };

    for (const key of ["pad", "perc", "lead"] as const) {
      const g = this.stemGains[key].gain;
      g.cancelScheduledValues(now);
      g.setValueAtTime(initGains[key], now);
      this.stemTimelines[key] = [{ t: now, v: initGains[key] }, { t: startAt, v: initGains[key] }];

      const src = this.ctx.createBufferSource();
      src.buffer = stems[key];
      src.loop = true;
      src.loopStart = 0;
      src.loopEnd = exactDurSec;
      src.connect(this.stemGains[key]);
      src.start(startAt);
      this.activeStems.push(src);
    }
  }

  // 三层复合拟音：0ms 瞬态 Click + 材质 Body + 空间 Tail，带无放回洗牌袋与 ±1.5 半音随机音高
  playLayeredImpact(
    transientPool: AudioBuffer[],
    bodyBySurface: Record<SurfaceKind, AudioBuffer[]>,
    tailPool: AudioBuffer[],
    surface: SurfaceKind,
    isHeavyHit: boolean,
  ): void {
    const now = this.ctx.currentTime;
    const layers: Array<{ key: string; pool: AudioBuffer[]; delaySec: number; baseGain: number }> = [
      { key: "tr", pool: transientPool, delaySec: 0.0, baseGain: isHeavyHit ? 1.0 : 0.78 },
      { key: `body_${surface}`, pool: bodyBySurface[surface], delaySec: 0.004, baseGain: 0.88 },
      { key: "tail", pool: tailPool, delaySec: 0.014, baseGain: isHeavyHit ? 0.65 : 0.35 },
    ];

    for (const layer of layers) {
      if (!layer.pool.length) continue;
      let bag = this.bags.get(layer.key);
      if (!bag) {
        bag = new FisherYatesShuffleBag();
        this.bags.set(layer.key, bag);
      }
      const buf = layer.pool[bag.pickIndex(layer.pool.length)];
      const src = this.ctx.createBufferSource();
      const gain = this.ctx.createGain();
      const semitoneOffset = (Math.random() * 2 - 1) * 1.5;
      const dbJitter = (Math.random() * 2 - 1) * 1.8;
      src.buffer = buf;
      src.playbackRate.value = Math.pow(2, semitoneOffset / 12);
      gain.gain.value = layer.baseGain * Math.pow(10, dbJitter / 20);
      src.connect(gain).connect(this.sfxBus);
      src.start(now + layer.delaySec);
    }

    if (isHeavyHit) this.duckMusicForTransient(5.5, 0.015, 0.32);
  }

  // 关键打击／语音侧链让位：15ms 快速压低配乐总线，320ms 平滑回升
  duckMusicForTransient(duckDb = 5.5, attackSec = 0.015, releaseSec = 0.32): void {
    const now = this.ctx.currentTime;
    const duckLinear = Math.pow(10, -duckDb / 20);
    const g = this.musicBus.gain;
    g.cancelScheduledValues(now);
    g.setValueAtTime(g.value, now);
    g.linearRampToValueAtTime(duckLinear, now + attackSec);
    g.exponentialRampToValueAtTime(1.0, now + attackSec + releaseSec);
  }

  // 非对称双级威胁迟滞（从首次观测到跌破阈值开始按帧步长上限 0.25s 累计持续时长）+ 下一拍量化平滑推子切换
  updateCombatIntensity(threatScore: number): void {
    if (this.musicStartTime === null || !Number.isFinite(threatScore)) return;
    const now = this.ctx.currentTime;
    const dt = this.lastUpdateAtSec === null ? 0 : Math.min(0.25, Math.max(0, now - this.lastUpdateAtSec));
    this.lastUpdateAtSec = now;

    if (threatScore >= 0.6) {
      this.wasBelowCombat = false;
      this.belowCombatSec = 0;
      this.wasBelowAlert = false;
      this.belowAlertSec = 0;
    } else if (threatScore >= 0.25) {
      if (this.wasBelowCombat) this.belowCombatSec += dt;
      else {
        this.wasBelowCombat = true;
        this.belowCombatSec = 0;
      }
      this.wasBelowAlert = false;
      this.belowAlertSec = 0;
    } else {
      if (this.wasBelowCombat) this.belowCombatSec += dt;
      else {
        this.wasBelowCombat = true;
        this.belowCombatSec = 0;
      }
      if (this.wasBelowAlert) this.belowAlertSec += dt;
      else {
        this.wasBelowAlert = true;
        this.belowAlertSec = 0;
      }
    }

    let nextState: CombatMusicState = this.desiredState;
    if (threatScore >= 0.6) {
      nextState = "combat";
    } else if (this.desiredState === "combat") {
      if (this.belowCombatSec >= 2.0) {
        nextState = "alert";
      }
    } else if (this.desiredState === "alert") {
      if (threatScore < 0.25 && this.belowAlertSec >= 4.5) {
        nextState = "explore";
      }
    } else if (threatScore >= 0.25) {
      nextState = "alert";
    }

    if (nextState === this.desiredState) return;
    this.desiredState = nextState;

    if (!Number.isFinite(now) || now < 0) return;
    const beatSec = this.effectiveBeatSec;
    const elapsed = Math.max(0, now - this.musicStartTime);
    const nextBeatTime = this.musicStartTime + Math.ceil(elapsed / beatSec) * beatSec;
    const fadeSec = beatSec * 2;
    if (!(fadeSec > 0 && nextBeatTime + fadeSec > nextBeatTime)) {
      throw new Error("Non-positive or precision-exhausted 2-beat crossfade window");
    }

    const targets: Record<CombatMusicState, [number, number, number]> = {
      explore: [0.85, 0.0, 0.0],
      alert: [0.80, 0.75, 0.0],
      combat: [0.75, 0.90, 0.95],
    };
    const [tPad, tPerc, tLead] = targets[nextState];
    for (const [key, target] of [
      ["pad", tPad],
      ["perc", tPerc],
      ["lead", tLead],
    ] as const) {
      const param = this.stemGains[key].gain;
      const pts = this.stemTimelines[key];
      const holdAtBeat = this.sampleStemGainAt(key, nextBeatTime);
      // 检查 nextBeatTime 是否处于某段尚未结束的进行中线性斜坡内（含恰好落在旧斜坡终点 p.t === nextBeatTime 的情形）
      const wasRampingIntoBeat = pts.some(
        (p, idx) => idx > 0 && pts[idx - 1].t < nextBeatTime && p.t >= nextBeatTime && pts[idx - 1].v !== p.v,
      );
      param.cancelScheduledValues(nextBeatTime);
      if (wasRampingIntoBeat) {
        // 用 linearRampToValueAtTime 重新锚定至截点插值值，保持 [上一锚点 -> nextBeatTime] 斜率不断裂、零跳变
        param.linearRampToValueAtTime(holdAtBeat, nextBeatTime);
      } else {
        param.setValueAtTime(holdAtBeat, nextBeatTime);
      }
      param.linearRampToValueAtTime(target, nextBeatTime + fadeSec);

      const kept = pts.filter((p) => p.t < nextBeatTime);
      if (kept.length === 0) kept.push({ t: now, v: this.sampleStemGainAt(key, now) });
      kept.push({ t: nextBeatTime, v: holdAtBeat }, { t: nextBeatTime + fadeSec, v: target });
      while (kept.length > 4 && kept[1].t < now) kept.shift();
      this.stemTimelines[key] = kept;
    }
  }
}
```

## 默认离线；运行时生成必须由玩法证明必要

**✅ 离线预生成＋引擎运行时混音。** 简单合成音、变体选择和动态配乐不要求神经网络现场推理。只有开放对话、玩家命名等确需未知内容，才评估运行时 TTS；关键命中反馈、节奏判定和必达剧情不可依赖远程生成按时完成。

运行时路线先明确服务端密钥、最大字数/费用、审核、缓存、超时字幕或固定台词回退、隐私与平台披露。厂商百毫秒推理时延不等于玩家端到端响应；服务或音色停止供应时必须仍能玩。

## 第二次修改后再验收

- **SFX：** 换一种材质并缩短尾音，检查辨识、起音、重复和旧事件引用
- **音乐：** 缩短乐句、增一个强度状态，反复切换探索→战斗→菜单→恢复，检查相位、尾音、重叠峰值和旧源未停
- **配音：** 分别改单独喊话与连续对白中间句，再缩短动作时窗；检查前后衔接、旧角色一致性、字幕／口型／后续触发，记录实际扩大到哪段重生
- **设备：** 检查格式、采样数、解码、并发声部、内存、动态范围与实际听感；自动检测通过不等于内容合格

记录淘汰、重生、全部成本和主动工时。两轮局部修改仍破坏旧资产，就撤回现成资源、较简单状态或较少配音，不无限重抽。上文短音案例已完成制作接入与规格二改，真实试听、引擎导入与目标设备混音仍须实机验收。
