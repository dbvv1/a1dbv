# devpool：多个 Agent 可以同时开发，不一定要同时抢验证资源

> S · 一手工程实践与公开实现 · DRESS CODE 产品工程师スー，2026-12-23 发布、12-24 更新。独有价值是把并行开发中的本机资源争用、实际验证版本、重复请求和生命周期分别解决，同时公开效果不如预期之处。本仓静态核读其 12-26 版本，未安装或运行。

[团队原文](https://zenn.dev/dress_code/articles/devpool-ai-agents) · [公开源码（固定版本）](https://github.com/SuguruOoki/devpool/tree/fe1c6c731294a7380194550dfe3a7421775bb513) · [前沿知识入口](../README.md)

<a id="memory-admission"></a>

## 1. worktree 解决文件争用，不解决主机资源争用

作者在同一台 24 GB MacBook Pro 上用 Codex、Claude Code 同时开发。不同 worktree 都正常启动类型检查和构建时，一次活动监视器截图里 tsrs 占 8.94 GB、esbuild 占 6.26 GB，另一 tsrs 占 3.16 GB；另一次交换空间达到 42.26 GB，随后还有内存不足警告（并未报告操作系统杀死进程）。一轮后端全量类型检查峰值为 15.6 GB，前端一次 `pnpm typecheck` 又会并行查三个包。此时再开 Agent 不一定增加交付速度。

后端本来有锁，前端却不参与。所有检查改为共用锁可减少内存峰值，但重复三次的请求还是逐个执行。于是作者写了独立调度器 devpool，注册要调度的项目与命令，以 PATH shim 接入普通开发命令，未识别命令仍照常执行。重点是共享实际资源的任务入口，而不是让每个 Agent 记住复杂指令。

仅限制进程数也不够：一个占 15 GB 的检查可能比三个轻量查询更重。将整台机器余量与分给后台工作的预算分开，再扣除正在使用/尚未实际使用的预约。两种扣账分别是：

- 管理任务预算：每个运行任务计入实际用量与预约量中较大者。
- 主机当前余量：已测主机占用本来就含这些任务已经用掉的内存，只再扣预约与实测之间尚未兑现的正差额；另考虑安全保留及可回收资源。

例如 8 GiB 机器已用 2 GiB、预留 1 GiB、另留给前台 2 GiB，单个后台任务估算 3 GiB。第一个进入后只给下一个留出约 2 GiB，即使 CPU 和并发名额还足够也不应另启动一个 3 GiB 任务。第一个实际开始用 2 GiB 后，主机占用变成 4 GiB，余量仍约 2 GiB，而不是重复扣全额预约变成零。

原文给出的基础算法可独立阅读[运行预约](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/scheduler/plan.go#L145-L154)与[动态余量](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/scheduler/plan.go#L570-L583)；[测试案例](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/scheduler/admission_test.go#L82-L102)还明确正常与压力警告态采取不同门限，这是调度策略而非 OS 硬资源限制。该版本另有实际 CPU、冲突、专属资源等门禁。

## 2. 让短检查尽快返回，但不能拿估算当实测收益

作者以项目、任务类、执行模式、是否冷启动划分历史，尚无足够样本时沿用保守配置；至少有默认五条有效正峰值记录后，取最近最多五十条的 P95（nearest-rank），乘 1.15 向上取整。成功和失败都可能提供内存观测。仅测一个文件的测试如果和全量测试混为一类，也会等到不必要的大预约释放。

作者的窄路径要求明确单 worker、少量文件等条件，匹配工作目录和调用参数等历史，有足够成功样本且无对应资源耗尽记录；以匹配窄任务历史的实际峰值最大值与原宽口径中位数较大者加余量。一组历史数据由 6,044 MiB 预约缩为 2,957 MiB；并未证实真实测试少用了一半内存，也没有测到实际开发等待减半。

反例是已有约 42 GB swap 不能单独证明眼下仍在严重换页。工具区分存量和相邻采样点之间的 swap 写出速率。一段十分钟实机观测的 CPU 最高点约 99.1%，同时约 479 MiB/s 写出，而调度器内管理任务为零。桌面其他进程、未接入的命令也可能是瓶颈。先看共享机器的实际瓶颈和缺多少资源，再决定降低检查并发、回收闲置服务或隔离重任务；不以 Agent 数、队列长度或固定预约代表总内存。

<a id="job-identity"></a>

## 3. 同一验证可以共享；旧代码的绿灯绝不能借给新代码

假设 Agent 请求核 A 版代码，队列等三分钟期间已改为 B。在原目录启动测试得到的结果可能属于 B。简单加锁不保证结果属于 A。devpool 的 sandbox 模式先捕获请求时工作树内容，包括暂存/未暂存的实际内容和纳入范围的未跟踪文件，再物化测试副本。[固定测试](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/snapshot/snapshot_test.go#L248-L276)故意在捕获后原地改写源文件，检查快照内容不变。

两种节省重复请求的方法需要不同身份：

| 真实请求 | 可以怎样省工作 | 应给原请求者什么结果 |
|---|---|---|
| 同一有效输入、命令、环境的检查正在排队或运行 | 单次执行、多方订阅（singleflight） | 对应那一条执行的真实结果 |
| 同一工作树、检查范围等，但旧快照还没开始，新版令其不再必要 | 替换排队的旧版本（latest-wins），保留已等的时间 | 原请求明确为已被替换（devpool 退出码 76）；新版独立验收 |
| 旧版本已经运行；或范围、环境等不能证明等价 | 保持独立结果，必要时另行安排当前版本；每次必须运行的副作用操作不合流 | 各自真实执行结果，不能冒用其他版本 |

[调度源码](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/scheduler/scheduler.go#L158-L195)只对排队/运行中的同 flight key 合流，同 latest key 不同输入只替换排队项；[替换及继承等待时间](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/scheduler/scheduler.go#L243-L260)、[同一键、跨范围及已运行的测试](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/scheduler/scheduler_test.go#L155-L198)与[完成任务不复用测试](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/scheduler/scheduler_test.go#L252-L287)分别约束这些行为。频繁更新同一验证的请求不会每次都排到队尾；长时间等待的大任务还应避免后续小任务不断占用它需要的资源。

**固定版本也有边界：** [当前 key 实现](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/internal/daemon/jobs.go#L532-L575)的默认 inplace 用 worktree 身份而不是内容哈希；仅 sandbox 使用快照并允许按 scope 替换，环境指纹仅包括 NODE_ENV、CI 和选定变量。浏览器、E2E、任意自定义命令等不合流/替换。快照未涵盖所有外部依赖或运行状态；[设置说明明确](https://github.com/SuguruOoki/devpool/blob/fe1c6c731294a7380194550dfe3a7421775bb513/docs/setup.md#L69-L86) sandbox 是工作副本，不是权限/网络隔离。所谓单次共享并不证明完整外部输入相等。对持续改动的真实候选，自己保留完整输入身份与对应结果，不直接把该工具默认行为当认证。

<a id="browser-lifecycle"></a>

## 4. 共享浏览器的收益不如预期，真正难点是何时停止

作者发现其 chrome-devtools-mcp 配置每个 MCP 会话启动并持有浏览器。方案是共享浏览器进程，分开浏览器 context 中的 Cookie 和 localStorage，最后租用结束后闲置约六十秒关停。

小型本地页面的双会话 headless 实测：独立实例为 292–296 MB / 14进程，共享为 252–263 MB / 11进程。增添的守护进程另占约 19 MB，每个 MCP Node 仍用约105–120 MB。这组小页面数据不足以解释此前出现的异常 Chrome 内存警告。该闲置关停试验才将管理浏览器占用降至零；另一次主动回收约176 MB。文章末 hirotaka421 的社区补充实验（KITE 2.0.1 stdio MCP，四进程 tools/list 后静置65秒、合计约286 MiB 未下降）也表明工具调用不再发生时进程仍可能存活。没有证明共享 context 是安全隔离或总开发性能更好。

一般项目无需专门守护进程。实际出现类似瓶颈后，先核浏览器/测试/服务器等真实生命周期与进程树，按需关闭不用的资源；只有不断重建且足够可隔离时才考虑共享。

## 5. 如何判断这种方案值得采用

先量实际重任务、等待、资源压力与候选身份，再比较共用锁或限制重检查并发的简单方案。确实反复触发相同检查或在等待中继续编辑，才增加有身份的合流、替换机制。保持实际失败可见、重要副作用各自执行、关键发布目标重新验收。评价时测从最新一次修改开始到**其本身被核实**的时间，同时记录总运行量、峰值与交换写速率、退出/被替换/超时等状态以及实际交付，不能只减检查次数。

原作者明确尚未测日常等待或 swap 降低，所以这里给的是可试的工程机制、源代码证据与有限真实观测，不是同任务受控生产效率比较。本仓也不建议无瓶颈先安装。相关知识：[实际反馈和版本身份](../runtime-verification.md#queued-verification-identity)、[验证成本计量](../models-and-evals.md#local-verify-feedback-latency)。
