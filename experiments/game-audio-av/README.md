# 让真正的游戏混音进入 A/V 录像，而不是只记录画布

一次 5 秒、无需麦克风和外部素材的窄实验。目标是让**既有游戏播放端和录制端共享同一个静音后的总线**，不是重新设计声音系统。测试使用原创合成诊断音（233 Hz 环境、997 Hz 事件），不是音乐、正式音效或商业品质样例。源码沿用本仓 MIT 许可。

## 真实消费者与接入边界

固定 FPS-Like main [51455d8](https://github.com/dbvv1/FPS-Like/tree/51455d8a7c703cf81054f69d41729d417e65f66e)：

- [audio.ts L568–570](https://github.com/dbvv1/FPS-Like/blob/51455d8a7c703cf81054f69d41729d417e65f66e/src/candidates/offline-training-v1/render/audio.ts#L568-L570) 的环境音增益直接接 `context.destination`；[L786–799](https://github.com/dbvv1/FPS-Like/blob/51455d8a7c703cf81054f69d41729d417e65f66e/src/candidates/offline-training-v1/render/audio.ts#L786-L799) 的空间声经过 panner 直接接 destination。若只录其中一条，会出现环境或事件声丢失而录像仍有音轨的假绿。
- [L366–373](https://github.com/dbvv1/FPS-Like/blob/51455d8a7c703cf81054f69d41729d417e65f66e/src/candidates/offline-training-v1/render/audio.ts#L366-L373) 从实际交互状态产生事件；[HUD L223–227](https://github.com/dbvv1/FPS-Like/blob/51455d8a7c703cf81054f69d41729d417e65f66e/src/candidates/offline-training-v1/ui/hud.ts#L223-L227) 已显示交互进度，是视觉与声音对照入口。不另造状态机。

用 [mix.mjs](mix.mjs) 做最小接口：

```js
const mix = createGameMix(context);
ambientGain.connect(mix.input); // 不再直接连 destination
spatialPanner.connect(mix.input); // 已有空间化、音量、优先级逻辑保留
mix.setMuted(true);              // 总线输出与录音共同静音
// 捕获同一混音的轨道（不是麦克风）
const recordingStream = new MediaStream([
  ...canvasOrAuthorizedScreenStream.getVideoTracks(),
  ...mix.audioStream.getAudioTracks(),
]);
```

实际工程只保留**一个** AudioContext 内的总线实例；逐一核对旧直连和旁路，避免重复音量或漏录。把取消/暂停/重开时停止或丢弃旧声的职责留给原声音生命周期；总线只控制音量，不会自动销毁旧声。示例合成事件提前安排 stop，测试后半段恢复时不会重播旧事件，不证明游戏真实中断逻辑。真实作品应按交互进入→提前松手取消→再交互→静音/恢复→暂停/重开走普通入口，不注入成功状态。按 input 与游戏事件的时间戳核对应帧；浏览器首次交互才会 resume 音频上下文。

示例把状态提示绘进 canvas，因此其录制含状态图层；FPS 的 DOM HUD 不会随 WebGL canvas 自动录入。要同时展示游戏 DOM HUD，捕获经过授权的游戏标签实际画面，避免录入其他窗口；若视频流自带音轨，明确选其中一个游戏总线，不叠加重复音轨。播放下载文件实际听辨（包括环境是否掩盖反馈），独立评判与画面顺序一致。帧时间另跑不录屏。**本示例不证明听觉可辨性，也不证明 FPS 已接入。**

## 本地复验（仅使用已有 Node、浏览器、Python、ffmpeg/ffprobe）

仓库根：

```sh
node --test experiments/game-audio-av/mix.test.mjs
python3 experiments/game-audio-av/verify_fixture.py
```

在获准使用的静态 HTTP 预览里打开 `experiments/game-audio-av/index.html`，保持页面可见并点击「录制合成样本」。下载 WebM，而不是截图或 MediaStream 的 track 数：

```sh
python3 experiments/game-audio-av/verify_audio.py relay-mix.webm
```

[verify_audio.py](verify_audio.py) 实际要求编码文件有一条音轨＋一条视频轨；解码音频后取每秒中央 300ms 窗口，分别验证环境、环境＋事件、取消事件仍保留环境、静音、恢复不重播、全片峰值。不接受“文件有音轨即可”。这是固定诊断频率和固定时间轴的门禁，不能拿它的阈值给真实游戏打分，也不要移动采样窗口迎合失败。超阈值先看当前设备实际 AudioContext 时间及编码音视频起始时间。

## 2026-12-25 实际证据及未验

| 证据 | 结果与边界 |
|---|---|
| Node v24.24.0 | 同一总线双目的地、mute 时间和断开假对象测试 **1/1 通过**；不执行真实 Web Audio |
| FFmpeg/ffprobe 7.1.6 | 在云端内存实际编码合成 VP8/Opus WebM 后用同一 verifier 复验：正例 **6/6**、事件音缺失的负例仅 `both_routes=false`，退出码 1。正例环境约 0.060、环境＋事件段 0.060/0.110，静音 RMS=0；不代表浏览器录制 |
| 真实浏览器 / 试听 | **未验证**：云端 Chromium 启动包装器存在但实际二进制缺失；独立云浏览器无法访问该 localhost，未安装、未绕过网络限制。仍需按上述入口实录和独立试听 |
| FPS 工程采用 / 整局 A/B | **未采用、未验证**，仅提供窄接线方案，现有案例作者在真实消费者内决定是否接入 |

