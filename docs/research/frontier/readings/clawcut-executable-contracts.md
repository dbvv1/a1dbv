# Clawcut：少读代码，怎样不丢掉工程意图？

**S · 社区一手 + 固定源码核读**｜Nick Taylor，[12-23 原文（12-26 更新）](https://dev.to/nickytonline/i-built-an-agentic-video-editor-without-reading-the-code-47l6)、[公开项目](https://github.com/nickytonline/clawcut)，2026-12-27 核。作者使用 Codex CLI GPT-6.3 Astra/high 构建桌面编辑器，另有内置本机 Qwen3 14B 和外部 Codex 操作入口。下文依据原文、公开修复和固定源码，未在本仓运行 Clawcut；不据此声称使用该模型就能少做人工审查。

## 1. 产品是反馈环境，而不只是演示

Clawcut 用自身时间线操作和导出实际制作演示。这使开发工作能在目标产品上暴露需求，而不是停在截图或测试报告。内置模型适合从自然语言提出语义编辑；已有明确帧区间的裁剪则由确定性逻辑完成。产品通过外部 MCP 操作已有编辑能力，让编码 Agent 能直接走一条原本人工拖拽的真实路径。

对编辑器、图形工具、配置台，先用已实现产品完成一件真的需要完成的工作，是比再列几十条 feature checklist 更好的错误发现入口；但演示成功只是一个场景。不要因为一次能用就宣告所有输入和平台均交付。若做无模型路径更直接，则保持普通确定性接口，不把每个用户操作重新交给推理。

内置 Agent 有项目级隔离，外部 Codex 仍遵循它本身的授权边界；二者不是可以互相替代的权限入口。可核拒绝证据区别安全拒绝与普通请求超时，不以另一角色绕过拒绝。源码和视频是两个不同证据层；本文未独立观看或实际操作该演示。

## 2. 从 PRD 漂移到可执行的状态契约

作者早已选定 XState，却发现实现用 hook 和隐含状态组合替代架构意图，对其进行重构并添加检查。这不是“强模型代码写不好”，而是**PRD 所选结构与实际实现可分离**：只检查界面正常工作无法发现多个布尔值制造出本来非法的状态。

假设某请求仍在生成，用户切换项目；旧异步回复随后到达。如果 UI 只根据一组普通标志控制显示，旧结果可能被错认成新任务。重点是确认什么事件、以什么身份、在哪个状态下有权改变产品状态，不是一定选用哪个 React 库。

在 [59dfe0b · AGENTS](https://github.com/nickytonline/clawcut/blob/59dfe0b53dcd9e95b388473e8b1797057425626d/AGENTS.md) 中，状态、事件、允许转换被显式定义，UI 从 owning machine 读状态，不另同步一份。现行规定属于该项目架构决定，简单局部 UI 无须照搬。该版本的 [CI](https://github.com/nickytonline/clawcut/blob/59dfe0b53dcd9e95b388473e8b1797057425626d/.github/workflows/app.yml) 对相对 base 变更运行 React Doctor，拿不到 base 用全量；这是架构卫生检查而非完整状态行为验证。

## 3. 模型检查与实际实现之间必须接线

在固定版本的 [agent-review.tla.ts](https://github.com/nickytonline/clawcut/blob/59dfe0b53dcd9e95b388473e8b1797057425626d/src/agent-review.tla.ts) 中，抽象模型描述一个请求生命周期。真实 [agent-review.test.ts](https://github.com/nickytonline/clawcut/blob/59dfe0b53dcd9e95b388473e8b1797057425626d/src/agent-review.test.ts) 不是只运行模型，而是把实际 XState actor 和模型从空闲、运行、取消中、审核等开始状态出发，用两个不同请求 ID 执行相同事件，再比较阶段、活动请求与方案归属。如果模型自身成立但实际 actor 不满足预期，普通 Vitest 就能发现差异。源码另有明确回归针对重复请求、重置后的迟到事件，以及比较帧失效后不能直接安装旧方案。

[CONTRIBUTING](https://github.com/nickytonline/clawcut/blob/59dfe0b53dcd9e95b388473e8b1797057425626d/CONTRIBUTING.md#agent-review-model) 明确：独立 model checker 可选本地运行，只用两个 ID 且到审核止，不覆盖 IPC、渲染及应用修改。因此不能说对整个产品做了形式化证明。执行这些行为测试也未必证明自己选的架构库覆盖所有状态。

**待试的最小借鉴**：当目标应用已经有取消、并发、重启后的状态错乱风险，先用一两条业务不变量、两个工作 ID、代表性交错事件与现有测试框架模拟真实状态接口；检查旧结果是否误改现在的状态。能由测试表示便不必增加专门的形式化工具。抽象层验证越有效，越要明确真实界面和执行层哪些还未覆盖。

## 4. 实际输出的内容，而非只看格式

[fa74f51 · 12-23 延迟音频修复](https://github.com/nickytonline/clawcut/commit/fa74f51f05f5d1eaa179f19a3dfb137a73736f8d) 是实际源码中值得读的例子：原媒体开头一秒没有音频 packet，如果把第一个样本当作时间零，剪辑、预览与输出时间可能错位。修复将缺失的前段置于正确时间轴，再计样本。

[新增回归](https://github.com/nickytonline/clawcut/blob/fa74f51f05f5d1eaa179f19a3dfb137a73736f8d/tests/test_export_content.py) 的做法尤其重要：构造一段前三秒可明确区分的合成素材，前一秒无包、后两秒分别为不同频率的测试音，裁剪后真实导出两种帧率，解码输出 PCM，核每个预期时间段的频率。并验证提取的开头静音、波形、预览以及剪辑路径。容器声明分辨率、时长、帧率都对也不能证明这些语义。

这类验证不需要昂贵的模型听所有音频，也不需人工亲眼看每帧：目标可客观测量，就用具可区分信号的夹具与实际最终消费者检查。至于审美、剪辑叙事和真实播放体验仍需要另外验收。公开测试存在不代表本仓已复跑；不把测试音任务当复杂媒体作品的完整质量测量。

## 5. 打包后，测试的对象改变了

原文最初只报告 macOS；后续 [PR #47](https://github.com/nickytonline/clawcut/pull/47) 在 12-25 合并，作者报告 [run 51725928825](https://github.com/nickytonline/clawcut/actions/runs/51725928825)、提交 [3e81786](https://github.com/nickytonline/clawcut/commit/3e81786b8ccba0cb6a95501acb09c5946cb2c29e) 上 Windows、macOS、Ubuntu 的开发与独立打包版本进行 native smoke：在另一个工作目录且 Vite 开发服务关闭时测试打包版，使用实际编译的 helper、合成短片输出并检查媒体、保存重开和退出。原作者仍区分尚未验证的手工系统交互与发布链；本仓未下载运行 artifact，也未重跑 CI。此处不保留易随版本变化的测试数量。

**改进并发验证时**也存在同一工作机资源争用：59dfe0b 的 AGENTS 记录同时跑多个模型负载或测试会因共享队列超时，被误当 flaky；Windows CI 将共享私有 pipe 的两组测试分配独立 runner，保留两个结果聚合成原 required check。不要通过放宽真实必要检查获得速度；先让争用消失再比较，见 [环境引起失败](../runtime-verification.md)。

## 6. 读懂宣传语和工程结果的区别

原文的价值是一个真实使用中的软件、一次架构走偏、实际的约束与可追溯修复。不是把极少阅读代码视为推荐实践，也不保证用户可交付的质量已达标。演示期间有变化可查，公开 hackathon 初始版本 [837ab8d](https://github.com/nickytonline/clawcut/tree/837ab8d543a02f1c68ab2aa7c2e3b5ef91007911) 和上述后来源码不能混作同期产物；其他评论者的独立数据不能归为本项目结果。

只在遇到匹配问题时借三件事：让产品本身成为反馈入口，让异步行为的契约接到实际实现，把最终内容与格式分开核。不要因此在普通小项目上统一增加状态框架、模型检查、全套 Agent runtime。没有同题对照，不能判断整体开发质量、时间、成本或推断其工作流优于其他模型。
