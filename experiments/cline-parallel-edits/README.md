# Cline：同文件并发编辑，核磁盘和业务结果

**同一文件的不同区段，仍按一个写入面接收。** Cline 基线的 `editor`／`apply_patch` 并发调用都报成功，却在实际磁盘上丢掉一项修改；工具回复不能替代整合后的项目测试。
**🧪 既有 #15419 候选在本次单进程消费者中修正了丢改动。** 它把两类工具放进共享路径队列，适合接收这一窄修；多 Agent／多进程仍沿用[长程路线的单写者分工](../../docs/decisions/long-tasks.md)。
**尚未合入，不更换工具默认。** 这里接收编译后 SDK 的真实文件编辑能力，不是 Cline 模型、CLI、Hub 或桌面全链路验收。

## 真实输入和观察

合成支付模块有两处独立错误：`net` 把折扣加上去，`tax` 用了旧税率。实际输入为：

```js
exports.net = (gross, discount) => gross + discount;
exports.tax = (net) => net * 0.10;
```

两个工具分别改为 `gross - discount` 和 `net * 0.20`。验收另起真实 Node 进程，从磁盘导入模块，断言 `net(100, 10) = 90`、`tax(90) = 18`、总价 `108`，并核 Git diff；没有模拟文件系统、队列、读写屏障或调度延迟。

| 同文件并发输入 | 每版样本 | 基线业务通过 | 候选业务通过 |
|---|---:|---:|---:|
| 同一 editor 实例 | 5 | 0 | 5 |
| 不同 editor 实例 | 5 | 0 | 5 |
| 同一 apply_patch 实例 | 5 | 0 | 5 |
| 不同 apply_patch 实例 | 5 | 0 | 5 |
| editor 与 apply_patch 混用 | 5 | 0 | 5 |

基线这 25 次均收到两条成功回复，但磁盘只保留一项修改：9 次总价为 `99`，16 次为 `132`。候选 25 次均保留两项并得到 `108`。这是本机自然交错的观察，不是所有机器的必现概率或速度指标。

两版另各有 5 个控制全部通过：editor／patch 顺序调用；缺失文本／hunk 拒绝后，同队列有效编辑及下一次修正仍可完成；两个不同文件的编辑经跨文件总价消费。错误调用保留为 rejected，不把外层观察脚本 exit 0 当每个业务测试通过。业务验收总计基线 **5/30**、候选 **30/30**。

## 采用边界

- 队列只协调**同一已加载 SDK 运行时中的规范化路径**，不覆盖其他进程、重复包实例、外部编辑器，也未合并符号链接／硬链接或 Windows 8.3 短路径别名身份；默认 `restrictToCwd` 也不是文件系统沙箱。
- 多文件 patch 仍逐文件落盘，失败可能部分生效；队列等待计入外层工具超时，超时不取消底层编辑。本次没有验证事务、超时取消或吞吐收益。
- 本次独立消费者没有测多文件 move、完整 SDK 在 Windows／macOS 上的编译与 executor 套件；部分相关组合仅有作者回归测试。

> **原生 Windows 补充实测（2026-12-12，直接驱动 `7e27552` 的 `file-edit-queue.ts`）**：在原生 Windows（`Node v22.23.2`，`win32`，`7.01s`，临时目录清零）直接以原生 TypeScript 导入固定候选的 `serializeFileEdits` 并跑 6 组并发实盘写测试（每组 5 次）：① 同路径（5/5）、文件名大小写变体 `pay.js` vs `PAY.JS`（5/5）、盘符大小写变体 `C:\...` vs `c:\...`（5/5）及双文件相反顺序 `[a, b]` vs `[b, a]`（5/5，无死锁）均全部保留两项修改，验证了源码中 `process.platform === "win32" ? filePath.toLowerCase() : filePath` 对大小写变体的保护；② **暴露两项真实绕过**：即使两端均经 `path.resolve()`，Windows 8.3 短路径与 `fs.realpathSync.native` 长路径指向同一物理文件仍得到不同队列 key，**0/5 通过**（1 次丢 `net`、4 次丢 `tax`）；直接向 `serializeFileEdits` 混传 `\` 与 `/`（未经调用方 `path.resolve()`）同样 **0/5 通过**（3 次丢 `net`、2 次丢 `tax`）。本补充仅直测 `file-edit-queue.ts` 原语，未在 Windows 复建完整 SDK 或运行 `editor`／`apply_patch` executor 与 macOS。

## 检查与版本

固定基线 `51f63e4` 与候选 `7e27552`，原差量 5 文件。核查时 main `a6507a62` 的两生产 executor 仍与基线一致。环境为 Linux x86_64、Node 24.22.1、Bun 1.4.2、Vitest 4.1.11、SDK core 0.2.0；两版均按原锁安装并关闭生命周期脚本，在隔离 HOME 中运行。

首次仅筛选 core 的安装漏了构建所需依赖，构建因缺共享 dist／tsc 失败；改用完整冻结安装并顺序构建 shared、llms、agents、core 后通过，原失败日志保留。这是准备错误，不归因于候选。

两版 SDK 构建、core 类型与 smoke 类型检查通过；整个 executor 目录基线 **87 通过／105 跳过**，候选 **102 通过／105 跳过**，各有 1 个测试文件跳过；候选五文件 Biome 通过。未跑完整 SDK 套件。上游该 head 的 SDK、VS Code 与 e2e 工作流均为 **action_required**，两个成功检查是依赖安全检查，不能当功能 CI 通过；评审机器人另报 `Failed（未能完成评审）`，未视为批准。

[结构化结果](results.json)保留分组、时间、失败与本地原始材料 hash。完整输入、真实工具返回、业务断言、Git diff 和固定源码对象包仅在本地保全，未把含环境路径的原材料公开。

**依据与核实**：[项目许可](https://github.com/cline/cline/blob/a6507a62a147db4a35e27f4294589742ccac5060/LICENSE)为 Apache-2.0，仓库观测约 7.12 万 stars；[使用者复现 #15417](https://github.com/cline/cline/issues/15417)、[既有候选及范围 #15419](https://github.com/cline/cline/pull/15419)、[共享队列源码](https://github.com/cline/cline/blob/7e2755275539fcdf77eaf1882642cc3d0afe36c4/sdk/packages/core/src/extensions/tools/executors/file-edit-queue.ts)。独立编译包消费者与原始回读核实于 2026-11-02；不提升长程页 🟡 或新增读者通过状态。
