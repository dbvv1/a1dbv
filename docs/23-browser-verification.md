# 23 · 前端与浏览器验证：从可见到可用

> 适用：Agent 实现 Web 页面、修交互 bug、验证 Canvas／WebGL2 应用、生成端到端测试。
> 评级：✅ 采用真实用户路径、四阶段时序断言与多层运行态证据；🧪 试用浏览器 MCP 交互探索与深层性能排障，稳定流程一律沉淀为原生 Playwright CLI 回归脚本（详见[研究记录](research/2026-10-10-audit.md)）。

## 30 秒结论

✅ **沿用户实际失败的入口和阶段验收，优先复用项目现有 Playwright CLI 测试代码／trace。** 首屏短暂出错或异步加载状态交错时，必须依次核验**脚本水合前（Pre-hydration）→ 慢网骨架态 → 交互终态 → 断网／报错恢复态**，同时挂接 `pageerror`、`console.error` 与 HTTP 4xx／5xx 拦截器，不只看最终一张静态截图。Agent 准备复现、多阶段断言与修后证据；人确认内容、交互手感和恢复是否符合需求。⛔ 部署成功不能覆盖同版本未解释的 Test 失败；Canvas／WebGL2 页面元素存在也不等于画面已正确着色；只有补足目标行为和相关检查，才接收修复。

**依据**： 按失败入口与四阶段验收、复用现有 Playwright／trace、部署成功不覆盖同版本失败；核实 2026-12-08。

<a id="当前最高水平真实失败会话还是现有阶段回归"></a>

## 什么时候值得引入原失败录制？

**现有 Playwright／trace 能重建故障就继续用；生产状态重建不了、且有获准的原会话时，才试把录制用于诊断和修后验证。** 核实际构建、权限、状态复现和接入成本，不能在新版重走原路径就不据此验收。Replay 团队的公开复盘是这个方向的实例，没有可独立检查的同题效果数据；Simon Willison 的固定修订提供脚本前、数据前及恢复的测试设计；[实际接收范围](#8-交付报告写到能复查)另看同版本回执。

依据：[Replay 团队自报](https://replay.io/blog/what-our-experimental-self-healing-software-loop-shipped-in-two-weeks)、[Simon 的固定修订](https://github.com/simonw/tools/commit/822d40df85b67430f824a7aab6f2f474c04d5194)、[当时的取舍与证据](research/2026-10-13-browser-healing-outcomes.md#p56真实失败阶段与同版本验收)，原核实 2026-10-21。

## 1. 为什么编译通过仍然不够

**按[产品承诺选证据](decisions/verification.md#按产品承诺选证据)，不要把构建、截图或 HTTP 200 当交付。** 截图不证明点击后的保存，HTTP 200 也可能携带业务错误，`<canvas>` 节点挂载成功也可能因 Shader 编译失败或纹理未就绪而渲染全黑帧；跨租户权限和完整无障碍须按各自承诺另验。

**实际案例：先确认检查覆盖的是哪个使用状态。** Ra & Apep 承诺无 JavaScript 可阅读，但旧版重启按钮依赖脚本。对端记录的本地前后对照显示：原有 12 项自检只覆盖滚动计算，旧版启用 JS 时全过，禁用 JS 时重启仍无效；换成原生锚点后，无 JS 场景恢复。动画、静态场景也复测通过。检查不必无限增加，应针对产品承诺选择状态；此处无需新工作流，关键是识别脚本依赖与原生功能。详见[固定版本和六场景记录](research/2026-10-12-codex-delivery-cases.md)。

**依据**： 固定版本和六场景记录（见上）；核实 2026-10-21。

## 2. MCP、CLI 与测试代码各做什么

**先按“一次性探索／深层排障／可重复回归”严分三者职责，默认把确定性验收写回项目原生 Playwright CLI 脚本。** 很多团队把 `@playwright/mcp`、`chrome-devtools-mcp` 和 `npx playwright test` 混用，导致每次回归都在烧多轮模型 token 或撞上宿主自动审批拦截。截至 2026 年 12 月，各路径的精确分工如下：

| 工具路径 | 基线版本（2026-12 核实） | 核心职责与最佳介入时机 | 成本、权限与工程边界（何时不该用它） |
|---|---|---|---|
| **原生 Playwright CLI 测试脚本**（`npx playwright test`） | `1.58+` / `1.62.0` | **确定性门禁与多阶段回归主干**：精确控制 `page.route` 时序闸门、水合前断言、故障注入、Canvas 像素探针与 CI 无人值守放行 | **首选验收落点**：零每步 LLM 往返开销、毫秒级并发、产生可复查 `.zip` trace；不适合在完全未知 DOM 上盲猜定位器 |
| **[`@playwright/mcp`](https://github.com/microsoft/playwright-mcp)** | `v0.0.85`–`0.0.86`（`≥0.0.69` 改为文件链接返回快照） | **交互式未知页面探索与定位器探路**：无 Shell 客户端或长状态探索会话，优先用 `browser_find` / `depth: 3` 定向读节点并提炼稳定 role／locator | 必须升级至 **`≥0.0.69`** 并配 `--isolated --image-responses omit`；避免全开 `--caps`（25→72 工具 / 3.9K→8.4K 固定定义）；**跑通一次后即转写为 `.spec.ts`**，不拿 MCP 充当日常回归 |
| **[`@playwright/cli`](https://github.com/microsoft/playwright-cli)** | `v0.1.23`–`0.1.24`（Playwright `1.62+` 内置 `npx playwright cli`） | **带 Shell 编码 Agent 的管道过滤与低空闲税探索**：后台守护保持浏览器，`.yml` 快照落盘后可直接用 `grep`/`jq` 预过滤再进上下文 | 空闲仅 ~47 token 头部，但加载完整 Skill 文件会一次性注入 **3.8K–6K tokens**；短任务直接让 Agent 读 `--help` 往往更省；长链交互若请求轮次多反而触发重放复利 |
| **Playwright Test Agents（Planner / Generator / Healer）** | `1.56`–`1.64`（`npx playwright init-agents`） | **快速生成测试计划（`specs/`）与首版 `.spec.ts`，及定位器自愈**（`1.59` 支持 `--debug=cli` / `npx playwright trace`，`1.64` 支持 WebMCP） | **严禁无审自动合并 Healer 改动**：Healer 可改断言或标 `test.skip`/`test.fixme` 制造假绿，必须配合下方离线 diff 门禁与人工对照 `specs/` 复核 |
| **[`chrome-devtools-mcp`](https://github.com/ChromeDevTools/chrome-devtools-mcp)** | `v1.15.0`（`60.9k` stars） | **Chrome 运行态深层诊断**：采集性能火焰图（LCP／CLS／长任务归因）、检查原始网络载荷、实时 `autoConnect` 排障与 `--memoryDebugging` 堆快照持有链分析 | 仅支持 Chromium 内核；职责是**查清为什么慢或内存为何泄漏**，修好后仍用 Playwright CLI 锁死性能／错误阈值 |
| **[`browser-use`](https://github.com/browser-use/browser-use) / [`stagehand`](https://www.npmjs.com/package/@browserbasehq/stagehand)** | `1.0.11` / `4.5.0` | 跨第三方动态站点的开放式自然语言操作编排 | 自身含模型推理不确定性，适合业务自动化探索，不适合作为被测前端仓库的零误报质量门禁 |
| **宿主内置浏览器（Claude in Chrome / OpenCode Desktop Browser）** | 随客户端更新 | 直接复用开发者已登录态、手工框选局部 DOM 交 Agent 微调样式 | 强依赖个人本地 profile 与缓存，无法在干净 CI 容器复现，绝不能替代 `--isolated` 回归 |

**最小可复制 `.mcp.json` 接入配置（仅在探索或性能诊断会话按需启用其一，用完即收）：**

```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@0.0.86", "--isolated", "--headless", "--image-responses", "omit"]
    },
    "chrome-devtools": {
      "command": "npx",
      "args": ["chrome-devtools-mcp@1.15.0", "--headless", "--isolated"]
    }
  }
}
```

> **自动化权限注意（Claude Code `v2.1.340+`）**：在 `auto` 模式下，一旦安全分类器判定某次浏览器／模拟器 MCP 动作（如 Playwright 点击外部或敏感按钮）存疑，**即使 `settings.json` 已配 `allow` 也会直接阻断退出**；CI 与确定性回归优先直接运行仓库内 `npx playwright test` 脚本，仅把交互探路与火焰图诊断留给 MCP。

```mermaid
flowchart TD
  Change["前端代码 / WebGL2 交互修改完成"] --> Build["1. 类型与构建通过 (仅证明语法，不代表页面可用)"]
  Build --> KnowDOM{"目标页面结构与失败复现步骤是否已知？"}
  KnowDOM -->|"未知页面：需先探路"| ExploreMCP["用 @playwright/mcp (--isolated) 读无障碍树走通一次路径"]
  ExploreMCP --> WriteSpec["提炼稳定 role / testId，固化为原生 Playwright .spec.ts"]
  KnowDOM -->|"已知：直接写或跑回归"| WriteSpec
  WriteSpec --> MultiStage["2. 原生 Playwright CLI 跑四阶段断言 + 错误监听器 + Canvas/长任务探针"]
  MultiStage -->|"报卡顿 / 内存驻留 / 复杂网络异常"| DevToolsMCP["3. 按需挂载 chrome-devtools-mcp 抓 Trace 或离线堆快照持有链"]
  DevToolsMCP --> WriteSpec
  MultiStage -->|"同 SHA 全阶段通过"| Done["4. 归档 Trace 与回执，人工复核真实可读性与交互手感"]
```

**浏览器是运行环境；DOM／可访问性树、截图、动作与事件时间线提供不同证据。** 按验收缺口选择对应通道：

| 需要判断的问题 | 最小反馈与实施选择 | 何时已有测试足够；仍缺什么 |
|---|---|---|
| 选中、禁用、保存结果是否正确 | 用现有浏览器输入/点击路径，读 DOM/可访问性状态，并断言保存后的业务结果 | 已稳定触发并验证相关结果时，不必为该语义判断增加截图循环；不能据此宣布布局或整体 UI 质量通过 |
| 间距、裁切、遮挡、素材或画布是否符合要求 | 查看当前构建在目标视口、目标状态的截图或帧像素统计；指定需修正的区域，并保留功能断言 | 已有视觉基线能覆盖并判定该要求时，复用它；结构树不能替代视觉验收，截图不能证明保存与后续交互 |
| 加载时点击无效、输入被重置或状态先后不对 | 保留真实输入发生时刻、动作前后状态及相关请求/事件顺序，用 `page.route` 受控延迟锁住水合前与慢网阶段 | 原测试能触发时序并验证结果时，复用测试；最终截图或最终 DOM 都可能漏掉中途丢失的输入 |
| 路径能完成，但用户找不到入口、误解结果或觉得难用 | 请代表用户完成具体任务，观察选择、误解和恢复，再把明确要求补进验收 | 自动检查继续覆盖客观要求；视觉相似度或模型评分不能独自替用户接受体验 |

**✅ 改表单、弹窗或展开菜单时，复用现有语义与键盘回归；需要补查标签、对比度等自动可检问题，再把 axe 接入已有浏览器测试。** 扫描前实际触发并等到待验状态，首页初态扫描不覆盖未激活或未渲染的菜单、弹窗等内容。已有违规暂不能修时，可记录“规则＋目标元素”的窄基线，避免为一处问题排除整个容器；按既定验收级别关闭不适用规则仍合理。role 定位成功和零违规都不能代替焦点、键盘及辅助技术实际使用检查。详见[固定官方机制与 GOV.UK 采用](research/2026-10-12-development-conditions.md#无障碍反馈扫描当前状态与保留必要检查)。

**稳定视觉基线继续用，过渡和暂停路径先验真实状态。** 默认下 Playwright `toHaveScreenshot()` 设 `animations: 'disabled'`（会结束有限动画并触发回调，或取消重播无限动画，并非暂停当前帧），而 `page.screenshot()` 默认 `allow`。终态截图应放在输入、暂停恢复／取消重开断言之后；若目标稳定态被截图准备改动，仅对该处设 `animations: 'allow'`。过渡期操作看 trace 或定向事件记录（`allow` 也不保证抓到调用瞬间）。详见[固定源码与历史报告](research/2026-10-12-development-conditions.md#截图稳定化结束动画不是保留当前状态)。

**原生 `<select>` 的展开菜单可能未被网页截图如实捕获，别仅据截图缺失就让 Agent 重写控件。** 只验选值与应用结果时优先用 `selectOption()` 并断言结果；要验展开层的可读性或遮挡时，再查看目标浏览器／系统的实际屏幕，语义选择不证明展开外观。详见[维护者说明与复现边界](research/2026-10-12-development-conditions.md#原生下拉菜单的截图与语义验收)。

**截图显露偏差，不保证下一次修改更好。** Design2Code-HARD 的同类视觉自修订在 GPT-4o 与 Claude 3.5 Sonnet 上方向不同；较新的 Sonnet 4.5 研究报告视觉与代码联合 critique 有收益，也有明显 token 增量，未隔离截图贡献。先针对缺口修一轮，对照前版与原断言，再决定是否继续；不默认固定三轮。详见[比较条件与限制](research/2026-10-12-development-conditions.md#交互界面按缺失观察选择反馈)。

不熟悉的页面可先探索真实结构和路径，稳定后写回现有测试。测试应通过浏览器输入接口执行点击、键盘等用户动作；直接用页面脚本设置组件状态或调用内部保存函数，只能辅助准备或诊断，不能代替该用户路径验收。不需要同时安装三套工具；优先复用项目 Playwright 配置、浏览器依赖与认证夹具，大量重复操作再比较 CLI/脚本的成本与日志完整性。

**依据**： [Playwright MCP 仓库](https://github.com/microsoft/playwright-mcp)、[Playwright CLI 仓库](https://github.com/microsoft/playwright-cli)、[Chrome DevTools MCP 仓库](https://github.com/ChromeDevTools/chrome-devtools-mcp)、[OpenCode v2.4 内置桌面浏览器](https://opencode.ai/changelog/v2.4.0)；[UI Verify 2026-11-06 六路对照](https://uiverify.ai/blog/playwright-cli-vs-mcp)、[TestDino 2026-11-20 19 版本实测](https://testdino.com/blog/playwright-mcp-token-cost)； GOV.UK 无障碍扫描采用； 截图稳定化行为； 原生下拉菜单截图边界； Design2Code-HARD 自修订比较；核实 2026-12-12。

### 2026-11/12 实证纠偏：`@playwright/mcp` ≥0.0.69 vs `@playwright/cli` 真实令牌账

**别再沿用“MCP 必然比 CLI 贵 4 倍”的旧口号——真正决定账单的是版本与查询粒度。** TestDino（2026-11-20）实测 `0.0.41`–`0.0.85` 19 个版本发现：自 **`0.0.69`（2026-03-30）** 起，`@playwright/mcp` 已改为落盘 `.playwright-mcp/*.yml` 并返回 79–97 token 链接（HN 首屏由 `15,317` 降至 `79` tokens），与 `@playwright/cli` 共用 `playwright-core`。UI Verify（2026-11-06）同题对照显示：每步读整页快照时 MCP（`163,786`）与 CLI（`163,804`）无差；改用定向查询（`445`–`465` tokens）或 CLI `grep`（`246` tokens）则相差 **~370×**。

- **何时选 `@playwright/cli`**：客户端自带 Shell、经常只改代码偶尔开浏览器（不延迟加载的客户端空闲税仅 `47` vs MCP `3,919` tokens），或需要用 `grep`/`jq` 在进上下文前过滤大页面；**短任务跳过安装完整 CLI Skill**（展开即占 `3.8K`–`6K` tokens），让 Agent 直接读 `--help`。
- **何时选 `@playwright/mcp`（≥0.0.69）**：客户端无 Shell、需要长状态探索，或用 `browser_find` 减少请求轮次；对话历史每轮重放，TestDino 短加购中 `MCP 0.0.85` 累计 token 反而低于 `CLI+Skill`。启用延迟工具搜索、默认能力集、`--image-responses omit` 与 `depth: 3` 作用域快照。
- **结构树盲区**：按钮颜色变更后无障碍快照字节级完全一致（UI Verify 2026-11-03），视觉回归不能只看 AXTree。离线预算建模、配置膨胀检查与 Healer 假绿审计见 [`experiments/browser-verify-token-and-healer-gate/`](../experiments/browser-verify-token-and-healer-gate/README.md)；实测明细与未验证边界（无他仓采用，云端配对账单未验证）见[一手核查](research/2026-12-12-playwright-cli-mcp-and-healer-audit.md)与[三仓实测](research/2026-12-17-async-readiness-trace-and-browser-verify-oss-trial.md)。

### 先让真实组件接住续改，再验完整应用

**已有 Storybook 的项目，默认用“当前组件源码＋直接行为测试＋目标 story play”接收复杂 UI 续改。** 比只构建或只测通用控件多一步：让真实 Panel／hook 走到新增状态；若项目没有这套入口且现有测试足够，不为它另建工具链。

1. 让 Agent 复用组件和应用端口，写出目标状态：正常选择、提交中、失败后恢复；保留用户真实输入与等待顺序。
2. 对新增路径补断言，运行选定故事并等待 play 完成、收集浏览器错误；反馈回同一实现，修后只重验受影响路径。
3. 用旧候选核关键回归确实失败，再接收修订；假服务验的是组件交互，持久化、真实后端和桌面宿主另回应用验收。

Maka 侧聊模型选择的独审发现两个问题：无效模型同时禁用了恢复选择器，发送又未等待模型写入。Agent 分开发送与选择就绪状态、让写入进入发送结算；同组测试旧候选 5 项失败、修后 82 项通过，四个目标 play 也在 Chrome 中通过。**可借用的是实际状态反馈，不是“装 MCP 就会更好”**：本次未调用 MCP，复用现有故事和测试即可完成这段接收。

起点：[自然需求与可还原补丁](collaboration/local-jobs/A-STORYBOOK-ADOPTION-001.md#执行与结果2026-10-25)、[执行命令与修订](collaboration/local-jobs/A-STORYBOOK-ADOPTION-001.md#本修订与实施席自查实际执行)。交接时要求 Agent 写明组件实跑与完整应用之间还缺哪一步，不把静态构建当交互通过。

**依据**： [Maka 固定消费者及独立差量复核](collaboration/local-jobs/A-STORYBOOK-ADOPTION-001.md#本地执行端最终独立差量复核)；82 项含既有用例，4 个 play 用假 WorkbarServices＋真实 Panel／Composer／hook，真实后端／Electron、完整应用与 a11y／e2e 未验；核对 2026-10-25。

### 诊断缺口：Chrome DevTools MCP

**🧪 页面请求失败或卡顿，现有证据不足时，再试 Chrome DevTools MCP。** 基线是项目 Playwright 测试/trace 与人工 DevTools；增量是把实时控制台、网络与性能诊断交给 Agent。只有找到原先难获的原因或减少抄日志才保留，稳定路径仍写回归。**安全边界**：浏览器内容可被读取/修改，localhost 不代表零外发；须用隔离测试 profile，核对统计、CrUX 与请求头脱敏开关，脱敏不保护全部正文、URL 或截图。

**🧪 已有堆快照，可让 Agent 离线追“谁持有对象”，不必先连接浏览器。** Chrome DevTools MCP（`v1.12.0+`，当前 `v1.15.0`）用 `--memoryDebugging` 开启分析：摘要→初始／清理后差量→对象查询→持有链，最后关闭快照；已有人工 DevTools 足够时沿用，不把大 JSON 全塞上下文。详见[官方机制与可复制入口](../experiments/browserless-heap.md)。

本仓原创建模示例在清空本地引用后仍找到 8 个对象，并取回 `ModuleLoader → LoadCache → ModuleJob → ModuleWrap → SourceTextModule → Cell → 对象` 链段；全程仅分析本地文件，未调用浏览器工具。ESM 模块缓存本身属预期行为；堆快照会扰动 GC 且可能含敏感数据，采集前先核来源与授权。

**依据**： [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp)、[请求头脱敏开关](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/docs/configuration.md)； 浏览器离线堆分析入口与示例； 快照扰动、敏感数据与收益边界；核实 2026-10-21。

## 3. 给 Agent 一个可验收的任务

复用[验收起手提示](decisions/verification.md#第一步把目标和保留项填进这段任务)。以新增收货地址为例，除了保存和刷新后的读回，验必填错误能被读懂且可用键盘修正、失败后输入保留且可重试、连续点击不会创建重复记录（另核服务端约束）；最后只清理本轮创建的数据。桌面和目标手机视口另查横向溢出与按钮遮挡。

**依据**：2026-10-21 整理。

## 4. 一次完整验证的顺序

**按本次交付选需要验证的路径，再依准备、就绪、用户操作、数据与视觉的顺序取证。** 复用已有有效检查；局部交互改动不自动扩成整个产品的验收。

1. **准备**：确认工作目录、启动命令、端口、测试账号、数据隔离和依赖服务。创建本次运行标识。
2. **就绪**：从实际浏览器访问当前构建的代表页面，再核相关 API。服务端自检成功不保证浏览器所在环境可达；遇到差异先核执行位置与服务入口，不先改产品代码。若待验的是加载过程，另从原入口保留数据尚未返回的阶段，不先把目标页面等到终态。
3. **走用户路径**：按角色/可访问名称或项目稳定 test ID 定位，用浏览器输入接口执行操作，并等待业务结果断言；若控件已向用户呈现为可操作，也要覆盖此刻的输入，不能统一推迟到加载完成。避免用固定 sleep 掩盖竞争条件。
4. **查运行故障**：检查 console error、失败请求、关键响应内容；第三方遥测失败与业务失败分开记录。
5. **验证数据与权限**：先明确保存承诺。本地保存（含偏好）验重新打开后的数据；服务端同步用绕过页面缓存的 API 读回本次记录，再按任务切换角色。只读展示承诺不改原文时，核业务写入请求及独立数据前后比较；读取 RPC 也可能用 POST，“无 POST”不是判据。Service Worker 可直接返回页面，新标签页不证明已同步，API 读回也不等于数据库耐久性；见[响应来源与固定回归](research/2026-10-12-development-conditions.md#service-worker响应来源决定保存与故障验收入口)。
6. **检查视觉**：按 §2 的反馈选择复用已有验收；布局、样式、遮挡或视觉质量属于要求时，仍保存必要尺寸与关键状态的截图，记录 viewport、主题、数据和浏览器版本。
7. **固化与清理**：将有价值的复现变成回归测试；保留运行报告，清理本次运行的数据和自己启动的进程。

**Memos 的实际接收分开用了这几种证据。** 前后端构建与 API 已通，早期执行入口却未能把页面交给浏览器；后来用受支持的正常桌面入口启动同一构建，才实际接收匿名过滤、键盘开关及刷新／导航偏好，产品代码未变。网络记录和 SQLite 原文比较支持“阅读不写 memo”；实际导出的 PNG 另核分享仍含完整原文，不能用 API 或页面截图代替导出文件。

**依据**： 七步顺序、就绪与数据检查； Service Worker 响应来源（正文链接），原核实 2026-10-21； [Memos 真实匿名页面接收](collaboration/local-jobs/A-MEMOS-BUILT-SMOKE-001.md#已完成范围)（2026-10-25 UTC 运行，2026-10-26 回流；仅匿名阅读，owner 写入／写后焦点及完整应用未验）。

### 首屏短暂失败：先验过程，再验终态

**用户报告“打开链接时闪出错内容”，先把该时段纳入测试。** Simon 的 Markdown 渲染工具收到这类投诉后，固定补丁在外部库之前根据 URL 选布局，并加入加载、Retry 和 Edit URL。新增 Playwright 测试分别暂停首个 CDN 脚本与 Gist 响应，检查 1280／390 宽、新 query／旧 hash 入口的中间状态，再检查成功输出与 503 恢复出口。源码支持这套测试设计，实际通过状态见 §8。

让 Agent 用已有路由控制重建阶段，结合 trace 核对顺序，保留四项检查；人确认每项预期，而非把“没有闪烁”当作完整目标：

1. **脚本前**：外部库尚未执行时，应该隐藏的编辑器、默认示例或旧内容是否已经露出；加载布局本身是否正确。
2. **数据前**：脚本可运行、业务数据仍在途时，占位是否可理解，可见控件是否按承诺可用。
3. **成功后**：放行数据，核最终文档与布局，以及原交互仍可完成。
4. **错误与恢复**：确认故障响应确实命中，再验错误提示、重试及修改输入后能继续；不能用一直隐藏内容换取“不闪错”。

**接收与撤回**：修后仍从原入口进入，阶段断言和恢复路径通过才接收对应范围；等待更久才绿、原触发条件被删除，或恢复出口丢失，就撤回“已修好”并恢复原检查。上述公开测试使用模拟 Gist 响应，390 宽也不是移动设备实测；真实服务和目标设备依产品承诺另验，详见[来源与范围](research/2026-10-13-browser-healing-outcomes.md#p56真实失败阶段与同版本验收)。

**依据**： Simon 的固定修订与新增 Playwright 测试； 四项阶段检查； 公开测试使用模拟 Gist 响应，390 宽不是移动设备实测；核实 2026-10-21。

### Playwright 多阶段端到端与 Canvas／WebGL2 帧探针完整模板（TypeScript）

**✅ 把“全局错误捕获 + 四阶段时序闸门 + 全视口网格 Canvas／WebGL2 非纯色像素探针 + `PerformanceObserver` 长任务断言”收进同一套可复制 TypeScript 模板。** 下方代码可直接放入 `tests/e2e/multistage-verify.spec.ts`：用受控 Promise 闸门精准停在**脚本水合前**与**慢网骨架态**，靠 `waitForResponse` 消除点击与重试的异步竞态，并在下一渲染帧按全视口网格采样像素亮度方差，拦截“DOM 绿灯但画布全黑／纯色卡死”。

```typescript
import { test, expect, type Page, type Route } from '@playwright/test';

function createGate() {
  let release!: () => void;
  const promise = new Promise<void>((resolve) => { release = resolve; });
  return { promise, release };
}

function attachRuntimeGuards(page: Page, expectedFaults: Map<string, number>) {
  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];
  page.on('pageerror', (err) => pageErrors.push(err.stack ?? err.message));
  page.on('console', (msg) => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
  page.on('requestfailed', (req) => {
    const reason = req.failure()?.errorText ?? 'requestfailed';
    failedRequests.push(`FAILED ${req.method()} ${req.url()} (${reason})`);
  });
  page.on('response', (res) => {
    const rawUrl = res.url();
    if (!rawUrl.startsWith('http://') && !rawUrl.startsWith('https://')) return;
    const url = new URL(rawUrl);
    const expectedStatus = expectedFaults.get(url.pathname);
    if (res.status() >= 400 && res.status() !== expectedStatus) {
      failedRequests.push(`${res.status()} ${res.request().method()} ${url.pathname}`);
    }
  });
  return {
    assertClean() {
      expect(pageErrors, 'Uncaught pageerror exceptions').toEqual([]);
      expect(consoleErrors, 'Unexpected console.error logs').toEqual([]);
      expect(failedRequests, 'Unexpected HTTP 4xx/5xx or network-failed requests').toEqual([]);
    },
  };
}

test('四阶段生命周期 + Canvas/WebGL2 非纯色帧探针 + 长任务预算验收', async ({ page }) => {
  const expectedFaults = new Map<string, number>();
  const guards = attachRuntimeGuards(page, expectedFaults);

  await page.addInitScript(() => {
    (window as unknown as { __longTasksMs: number[] }).__longTasksMs = [];
    if (
      'PerformanceObserver' in window &&
      PerformanceObserver.supportedEntryTypes?.includes('longtask')
    ) {
      const obs = new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          (window as unknown as { __longTasksMs: number[] }).__longTasksMs.push(entry.duration);
        }
      });
      obs.observe({ entryTypes: ['longtask'] });
    }
  });

  const scriptGate = createGate();
  const dataGate = createGate();
  await page.route('**/assets/app-bundle*.js', async (route: Route) => {
    await scriptGate.promise;
    await route.continue();
  });
  await page.route('**/api/scene-config', async (route: Route) => {
    await dataGate.promise;
    await route.fulfill({ status: 200, contentType: 'application/json', body: '{"sceneTitle":"Orbital Dock","ready":true}' });
  });

  // 阶段 1：脚本水合前（Pre-hydration）——不闪错误横幅，交互提交按钮不可过早启用吞点击
  await page.goto('/viewer?scene=orbital', { waitUntil: 'commit' });
  await expect(page.locator('[data-testid="fatal-error-banner"]')).toBeHidden();
  await expect(page.getByRole('button', { name: '保存视口标注' })).toBeDisabled();

  // 阶段 2：慢网骨架态（Slow-network skeleton）——放行脚本、卡住业务数据
  scriptGate.release();
  const skeleton = page.locator('[data-testid="scene-skeleton"]');
  await expect(skeleton).toBeVisible();
  await expect(page.getByRole('button', { name: '保存视口标注' })).toBeDisabled();

  // 阶段 3：交互终态 + 全视口网格 Canvas/WebGL2 帧像素非黑屏/非纯色与长任务探针
  dataGate.release();
  await expect(skeleton).toBeHidden();
  await expect(page.getByRole('heading', { name: 'Orbital Dock' })).toBeVisible();

  const canvasHealth = await page.evaluate(async () => {
    await new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
    const canvas = document.querySelector('canvas');
    if (!canvas || canvas.width === 0 || canvas.height === 0) {
      return { ok: false, reason: 'missing_or_zero_sized_canvas', maxLongTaskMs: 0 };
    }
    const gl = (canvas.getContext('webgl2') || canvas.getContext('webgl')) as WebGLRenderingContext | null;
    const w = canvas.width;
    const h = canvas.height;
    let fullPixels: Uint8Array | Uint8ClampedArray;
    if (gl) {
      if (gl.isContextLost() || gl.getError() !== gl.NO_ERROR) {
        return { ok: false, reason: 'webgl_context_lost_or_gl_error', maxLongTaskMs: 0 };
      }
      fullPixels = new Uint8Array(w * h * 4);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, fullPixels);
    } else {
      const ctx2d = canvas.getContext('2d');
      if (!ctx2d) return { ok: false, reason: 'no_readable_context', maxLongTaskMs: 0 };
      fullPixels = ctx2d.getImageData(0, 0, w, h).data;
    }
    const stepX = Math.max(1, Math.floor(w / 32));
    const stepY = Math.max(1, Math.floor(h / 32));
    let nonBlack = 0;
    const luminances: number[] = [];
    for (let y = 0; y < h; y += stepY) {
      for (let x = 0; x < w; x += stepX) {
        const i = (y * w + x) * 4;
        const lum = 0.2126 * fullPixels[i] + 0.7152 * fullPixels[i + 1] + 0.0722 * fullPixels[i + 2];
        if (fullPixels[i + 3] > 0 && lum > 8) nonBlack += 1;
        luminances.push(lum);
      }
    }
    const mean = luminances.reduce((a, b) => a + b, 0) / Math.max(1, luminances.length);
    const variance = luminances.reduce((a, b) => a + (b - mean) ** 2, 0) / Math.max(1, luminances.length);
    const tasks = (window as unknown as { __longTasksMs: number[] }).__longTasksMs ?? [];
    return {
      ok: nonBlack > 8 && variance > 12.0,
      reason: `nonBlack=${nonBlack},variance=${variance.toFixed(2)}`,
      maxLongTaskMs: tasks.length ? Math.max(...tasks) : 0,
    };
  });
  expect(canvasHealth.ok, `Canvas frame probe failed: ${canvasHealth.reason}`).toBe(true);
  expect(canvasHealth.maxLongTaskMs, 'Main-thread blocking LongTask exceeded 200ms').toBeLessThan(200);

  // 阶段 4：断网/报错恢复态（等待 HTTP 503 响应 -> 精确核验命中与草稿保留 -> 等待重试 200 成功）
  let faultHits = 0;
  let shouldFail = true;
  expectedFaults.set('/api/annotations', 503);
  await page.route('**/api/annotations', async (route: Route) => {
    if (shouldFail) {
      faultHits += 1;
      await route.fulfill({ status: 503, contentType: 'application/json', body: '{"error":"upstream_unavailable"}' });
      return;
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: '{"savedId":"ann-01"}' });
  });

  const noteInput = page.getByLabel('标注说明');
  await noteInput.fill('主推进器法兰盘间隙正常');
  const faultResPromise = page.waitForResponse(
    (res) => URL.canParse(res.url()) && new URL(res.url()).pathname === '/api/annotations',
  );
  await page.getByRole('button', { name: '保存视口标注' }).click();
  const faultRes = await faultResPromise;
  expect(faultRes.status(), 'Expected injected 503 fault response').toBe(503);
  expect(faultHits, '503 fault route must actually be hit (not bypassed by SW)').toBe(1);
  await expect(page.getByRole('alert')).toContainText(/服务暂不可用|重试/);
  await expect(noteInput).toHaveValue('主推进器法兰盘间隙正常');

  shouldFail = false;
  expectedFaults.delete('/api/annotations');
  const retryResPromise = page.waitForResponse(
    (res) => URL.canParse(res.url()) && new URL(res.url()).pathname === '/api/annotations',
  );
  await page.getByRole('button', { name: '重试保存' }).click();
  const retryRes = await retryResPromise;
  expect(retryRes.status(), 'Retry request should recover with HTTP 200').toBe(200);
  await expect(page.getByRole('status')).toContainText('已保存');
  guards.assertClean();
});
```

> **WebGL2 `readPixels` 注意事项**：若产品渲染循环未开启 `preserveDrawingBuffer: true`，默认帧缓冲在合成提交后可能被浏览器清零；探针应在同一 `requestAnimationFrame` 渲染回调末尾采样，或仅在测试环境 URL 参数下开启 `preserveDrawingBuffer`，避免为测试常驻损耗移动端显存带宽。

**依据**： [Playwright Hydration 官方指南](https://playwright.dev/docs/navigations#hydration)、[Simon Willison 多阶段测试提交 `822d40d`](https://github.com/simonw/tools/commit/822d40df85b67430f824a7aab6f2f474c04d5194)；2026-12-12 在 Node v22 原生 TypeScript harness + 本地真实 HTTP 服务完成对照实测并修复 `click()` 异步竞态与采样/豁免缺陷，明细见[模板实测记录](research/2026-12-12-browser-verification-template-trial.md)；**适用边界**：本仓未安装 `@playwright/test` 与 Chromium，真实浏览器 WebGL2 帧缓冲行为标为未验证，需在目标前端仓安装 Playwright 后按同入口复测。核实 2026-12-12。

### 其他交互失败的分流

**点击被拦截时，先区分选错目标、真实遮挡和工具误报。** 优先点用户实际操作的控件，例如样式开关的可见 label；保持原业务断言，不为通过而删除遮罩或换成内部函数。若匹配已知浏览器／DOM 命中缺陷，核工具修复版本，再在原结构用普通点击复测。Keycloak 与 Playwright 的维护链分别支持这两种选择，详见[维护链](research/2026-10-13-browser-healing-outcomes.md#点击补研目标遮挡与命中检查误报分流)。`force` 会跳过等待与命中检查，正常返回也不保证原目标收到点击；仅在局部诊断时核对目标响应，不作统一修复开关。

**弹窗内现成控件失效，先核底层组件与 Portal 的挂载位置。** 如果任务仍需模态隔离，优先比较局部接回弹窗容器与换用兼容组件，再走选值、键盘切换、关闭后焦点返回的完整路径；只为点中选项设置 `modal={false}` 会同时改变其他行为。shadcn 的 Base UI Combobox 与 Radix Dialog 混用案例中，用户分别采用容器补丁或替换 Dialog；另有人撤掉模态后发现背景效果消失。需求本就允许操作背景时，非模态仍是合理选择。该容器补丁尚未合入上游，详见[固定补丁与不同用户回执](research/2026-10-13-product-feedback-contract.md#shadcn弹层组合先保所需模态行为再选局部修复)。

**控件可见、启用，不等于监听器已经就绪。** Playwright 官方 hydration 说明指出：过早启用的控件可能吞掉点击，输入也可能随后被重置；可在慢网络下于控件出现时操作以复现。修复方向是让应用在功能就绪前禁用控件，而不是给测试增加等待来避开用户会遇到的窗口。截图和可操作性检查都不能单独证明输入已被业务处理。

**已复现旧状态停滞、根因仍不明时，补关键状态的时间线。** 保留实际失败构建，复用现有浏览器和临时日志，只记录能区分假设的事件顺序；确认触发条件后写入回归，移除日志再复测原路径。React 的历史 `useDeferredValue` 在生产／开发构建表现不同；作者记录 Claude 以生产构建复现、阅读相关源码并加日志定位后修复，注意临时日志可能改变并发时序，详见[原帖、固定补丁与证据边界](research/2026-10-12-development-conditions.md#react生产构建故障中的定向日志)。

截图与日志必须来自当前构建和本次运行，不能引用旧产物作为验收。无法启动后端时，mock 可以验证前端分支，但报告应明确未覆盖真实集成。

**故障注入要验实际命中。** `page.on('request')` 收到事件，不代表 `page.route()` 回调能拦截该请求；在支持 worker 请求观测／路由的 Chromium 上，可用 context 路由处理 Service Worker 发出的可拦截网络请求，并核对归属、命中及故障响应。普通 API mock 可考虑禁用 worker，但产品承诺离线功能时应保留。只注册 500／断网规则不算覆盖恢复路径。详见[官方测试与工具反例](research/2026-10-12-development-conditions.md#service-worker响应来源决定保存与故障验收入口)。

**修改输入控件时，把候选确认与业务提交分开验。** Agent 可查事件与写状态竞争回归；人用目标 OS／输入法确认候选不误发、随后提交正文完整，取消后保留约定草稿。文本注入适合查值，却不经过真实候选窗。涉及富文本时同时核文档结构；承诺持久草稿时再验重开。原有保存、权限、重复提交与视觉检查仍适用。详见[Hermes／Lexical 的固定修复与验证边界](research/2026-10-12-development-feedback.md#输入控件修改后先分开组合输入与业务提交2026-10-20)。

**依据**： Keycloak 与 Playwright 的点击命中维护链； shadcn 弹层组合的固定补丁与不同用户回执（容器补丁尚未合入）； [Playwright hydration 说明](https://playwright.dev/docs/navigations#hydration)； React 生产构建定向日志单例； Service Worker 故障注入与路由； Hermes／Lexical 输入控件修复与验证边界；核实 2026-10-21。

## 5. 浏览器状态也是测试输入

**把浏览器会话状态当作测试输入，固定来源再验收。** Playwright MCP 支持持久化 profile，也支持 `--isolated` 在内存中保留 profile；`--storage-state` 可为隔离会话提供初始存储状态。

**给 Agent 明确的会话输入**：首次访问用干净会话，已有用户用指定测试状态；新页面不等于干净会话。记录登录、cookies、local storage、service worker 及测试数据来源。无人值守试验不用真实个人 profile；可能含凭证的 storage-state 须受控保存，不提交公开仓库。

**已有用户的前端更新，验收输入还要包含发布前的旧页。** 按 [18 的任务分流](18-team-adoption.md#agent-更新前端先给旧用户的验收输入)准备“旧页启动→发新版→继续操作→新旧标签并存→安全换版”回归，分核原始响应版本、真实路由、草稿／写入结果、保护到期与未覆盖请求，并由人确认不可丢状态。**✅ 交付入口优先复用应用已有浏览器回归**：只读任务验允许刷新后的恢复续行；草稿不可丢时验原文保留／恢复及提交读回（单 ID 传播或模拟版本检测仅作机制诊断，测试开关不进生产）。详见[两种任务卡](research/2026-10-12-development-feedback.md#跨发布判定器诊断入口与交付入口)。

**依据**：Playwright MCP 持久化 profile、`--isolated` 与 `--storage-state` 文档及跨发布旧页回归设计（2026-10-21 核实）。

## 6. 自修复测试的边界

**Agent 可以探索新的元素定位方式，但先按失败性质决定改定位器、改断言、修应用还是报告歧义。**

| 失败 | 允许的处理 | 不应做的处理 |
|---|---|---|
| 无害的 DOM 重构 | 调整定位器，保留业务断言 | 删除检查以恢复绿色 |
| 按钮名称有意变更 | 对照需求同步断言 | 仅因测试失败就接受任意文案 |
| 一个入口拆成不同业务动作 | 用原需求区分目标，补能区分结果的验收；意图仍不明才询问 | 任挑一个能让旧断言通过的新按钮 |
| 提交不再保存数据 | 修复应用或报告缺陷 | 把“保存成功”改成“按钮存在” |
| 用例间数据冲突 | 隔离夹具并重跑 | 无限增加重试次数 |
| 动画或异步竞争 | 等待明确业务状态 | 统一加入长 sleep |

**页面迁移后，先确认测试实际进入新版，再核本次记录的完整结果。** 新旧页面并存时，同样的环境标签可能落到不同版本；按页面实际状态适配定位器，继续检查本次提交的数据及后续操作。列表切换若改变搜索范围，应重新搜索并等待目标记录，不能把旧计数或控件恢复可用当作业务完成。WordPress Forms 的真实迁移修订保留了提交、查收、垃圾箱与恢复路径。详见[固定补丁、评审和回执](research/2026-10-13-browser-healing-outcomes.md#真实页面迁移先核实际分支与本次记录)。

**保留原断言，也可能选错任务。** E2E-Self-Heal 的受控场景把一个提交按钮拆成 Save draft 与 Publish，两者都满足旧的 Thanks! 断言；公开修后运行仍将歧义场景修成绿色。先核原需求能否区分新动作，已有依据时据此修定位器与验收，没有依据就报告歧义，不能靠定位唯一或测试变绿替人选业务。详见[固定场景与修后证据](research/2026-10-13-browser-healing-outcomes.md#保留断言之后动作含义仍可能改变)。

**修测试前，连同结果写清必要的前置状态；修后仍走这个状态。** 公开受控运行中，Agent 能修正错误定位器并继续检出计数不增，也会保留账号名断言、却删掉触发登录故障的导航条件而通过。合法的地址修复应保留所需状态，不必锁死无关 URL；已有故障复现可复用来检查修后测试是否仍能检出原问题。详见[原任务、补丁与前后报告](research/2026-10-13-browser-healing-outcomes.md#修后仍走原状态而非只保留结果断言)。

生成测试与评判测试不能共享“无论如何让 CI 变绿”的目标。关键流程由人确认验收语义，Agent 可以修改实现与定位细节。

Playwright 官方 healer（`1.56`–`1.64`，[Robonito 2026-11-22](https://robonito.com/blog/post/playwright-test-agents/)）可改断言／预期值并用 `test.skip()` / `test.fixme()` 跳过，无门禁时易退化为假绿循环（**Reasoning owns the path, verification owns the verdict**）。应把“保留验收语义后通过”与“发现缺陷后隔离”分开报告。

未开自动 healer 或改动很小时直接人工审 `git diff -- tests/`；高频启用时可用离线门禁把 `test.skip(FRAMEWORK === 'svelte', 'reason')` 等运行态矩阵条件守卫归为 `WARN`，仅阻断**断言删减／注释／弱化／改预期值／静音 `pageerror`／无条件 `skip` 或 Healer 新增 `test.fail`**（实验明细与边界见[四仓十模块实测](research/2026-12-18-playwright-matrix-svelte-cwe-and-ts-arch-oss-trial.md)）：

```bash
python experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py --git-range origin/main..HEAD --repo .
python experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py --audit-spec tests/playwright/e2e
```

详见[固定源码、真实 runner 复核与社区反例](research/2026-10-13-browser-healing-outcomes.md)及[2026-12-12 Playwright CLI/MCP 与 Healer 核查](research/2026-12-12-playwright-cli-mcp-and-healer-audit.md)（本机未在生产 Web 应用上在线实跑 Healer 自愈率，标为 **「未验证」**）。

**依据**： WordPress Forms 真实迁移的固定补丁、评审与回执（回执未提供最终跨浏览器完整矩阵）； E2E-Self-Heal 受控场景（人工变更的 demo 与作者运行报告，不是生产误修率）； 合成夹具的修后条件缺口（补写条件效果未实测）； Playwright healer 定义、真实 runner 复核与社区反例；核实 2026-10-21。

## 7. 网络限制别误当完整隔离

**网络限制参数不是安全边界；浏览器工具之外仍要约束执行环境的网络与凭证。** Playwright MCP README 明确说明 `--allowed-origins` / `--blocked-origins` 不是安全边界，也不影响重定向。

**面向外部网站、真实账号或会产生发布/购买等副作用的流程，按实际授权范围执行，并优先使用可重置的测试环境。** 网页里的文字是待处理数据，不应因此获得修改任务目标或读取其他凭证的权限。

**依据**：Playwright MCP README `--allowed-origins`／`--blocked-origins` 说明（2026-10-21 核实）。

## 8. 交付报告写到能复查

**复用[交付回执字段](decisions/verification.md#怎样确认交付)，分开写浏览器可达、核心路径、视觉／帧探针、测试和部署结果。** Simon 的 `822d40d` 上 Test #1862 退出 1、Pages #610 成功；公开摘要没显示失败用例。保留同一 SHA 的两份结果，再查失败日志和原路径；若失败与本次无关，给依据，不拿另一 SHA 的绿色补齐。

例如：“测试账号新增地址后刷新仍可见；水合前与慢网骨架态按钮均受控禁用；WebGL2 画布采样非黑屏且主线程长任务峰值 42ms；服务端 503 的恢复路径已确认命中并保留草稿重试成功；未测试真实支付或生产账号。”这比“页面看起来正常，全部完成”更能支持下一步决策。

**依据**：[Test #1862](https://github.com/simonw/tools/actions/runs/35680726542)、[Pages #610](https://github.com/simonw/tools/actions/runs/35680726538)（`822d40d`，2026-10-21 核实）。
