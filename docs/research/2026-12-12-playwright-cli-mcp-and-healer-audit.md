# 2026-12-12 · Playwright CLI vs MCP 令牌实证纠偏与 Test Agents Healer 假绿门禁核查

> 核查日期：2026-12-12 · 定位：通用 AI Coding 浏览器验收选型与防假绿门禁一手复核。
> 原则：区分 2026 年初已过时传闻与 2026-11/12 最新实现，显式标注样本局限与未实测项。

## 1. 一手来源与关键实证

### 1.1 `@playwright/mcp` ≥ 0.0.69 与 `@playwright/cli` 令牌成本纠偏

- **过时口号的来源**：2026-02-06 Playwright 官方对比视频在旧版 `@playwright/mcp`（≤ `0.0.68`）上演示同一 `playwright.dev` 任务消耗约 `114,000` tokens（MCP）vs `26,800` tokens（CLI），由此衍生出“MCP 必然比 CLI 贵 4 倍”的流行说法。
- **架构拐点（2026-03-30，v0.0.69）**：
  - [TestDino 19 版本实测（2026-11-20）](https://testdino.com/blog/playwright-mcp-token-cost) 并排安装 `0.0.41` 至 `0.0.85` 共 19 个版本，在 `1280×720` 无头 Chrome 打开 6 个公开页面并以 `o200k_base` 计数：
    - `0.0.41`–`0.0.68` 每次 `browser_navigate` 直接内联整页无障碍树（Hacker News `15,317`、GitHub 仓库页 `19,729`、Wikipedia `16,295` tokens）。
    - 从 **`0.0.69`（2026-03-30）** 起至 `0.0.85`（2026-11-09），`browser_navigate` / `click` 改为将快照写入 `.playwright-mcp/*.yml` 并仅返回链接（79–97 tokens，Hacker News 降幅 **99.5%**），与 `@playwright/cli` 采用同一设计。
  - [UI Verify 同题六路对照（2026-11-06）](https://uiverify.ai/blog/playwright-cli-vs-mcp) 核实 `@playwright/mcp@0.0.84` 与 `@playwright/cli@0.1.23` 固定同一 `playwright-core` 构建（`1.65.0-alpha-2026-10-30`），同一次点击分别返回 `279` 与 `280` 字符。
- **真正拉开 ~370× 成本差距的是“怎么读页面”，而非协议形态**：
  - UI Verify 在 `playwright.dev` 查最新版本标题任务上测得：
    - 每步读整页快照：MCP `163,786` tokens vs CLI `163,804` tokens（旧版 MCP `0.0.40` 为 `179,848`），接口差异仅 ~5%。
    - 定向读取（`browser_find` / `find` + `eval`）：MCP `445` tokens vs CLI `465` tokens。
    - CLI 将落盘 `.yml` 快照直接管道给 `grep`：仅 `246` tokens（相对整页读取差约 **370×**）。
- **固定税与 Skill 展开税（容易被忽视的反转点）**：
  - TestDino 测得 `@playwright/mcp` 工具定义随版本增长 **78%**：`0.0.41`（21 工具 / `2,203` tokens）→ `0.0.85` 默认集（25 工具 / `3,919` tokens）→ `0.0.85` 全开能力（72 工具 / `8,391` tokens）。
  - 客户端行为决定启动税：Claude Code 默认开启工具延迟搜索（Tool Search），挂载 Playwright MCP 启动仅增 `294` tokens；设 `ENABLE_TOOL_SEARCH=false` 时跃升至 `6,860` tokens（UI Verify 测得）。OpenCode 等不延迟加载的客户端首轮即多 `4,607` tokens（TestDino 测得）。
  - **CLI Skill 展开反转**：`@playwright/cli` 的 Skill 头部在空闲时仅 `47` tokens，但一旦 Agent 加载完整 Skill 文件，立即注入 `3,760`–`6,000` tokens（UI Verify 在 Claude Code `2.1.316` 实跑短任务：裸 CLI 读 `--help` 中位数 `1,442` tokens，MCP+Tool Search `1,724` tokens，而加载 CLI Skill 的会话跃升至 `~6,800` tokens）。
- **“累计处理 tokens”与对话重放复利**：
  - TestDino 在 OpenCode `1.18.35`（`opencode/big-pickle`，每工具 2 轮加购流程）中测得：`MCP 0.0.85` 平均 `12–13` 次请求、峰值上下文 `30K–32K`、累计处理 `266,247` tokens（其中 `90.8%` 为缓存命中读取，按 2026-11 Sonnet 5.5 价目建模约 `$0.08`/次）；`CLI 0.1.24 + skill` 需要 `20` 次请求、累计处理 `554,973` tokens；旧版 `MCP 0.0.68` 累计 `673,253` tokens。
  - 6 项实测有效的 MCP `0.0.85` 降本参数（TestDino，Wikipedia 页对照）：
    1. 用 `browser_find` 替代整页快照：`17,226 → 397` tokens；
    2. `browser_snapshot` 传 `depth: 3` 或 `target`：`17,226 → 415` tokens；
    3. `browser_snapshot` 传 `filename` 落盘：`17,226 → 46` tokens；
    4. 启动参数加 `--snapshot-mode none --codegen none`（非录测试场景）：单次点击 `86 → 27` tokens；
    5. 启动参数加 `--image-responses omit`（或截图传 `filename`）：避免每张 `1280×720` 截图内联 `~1,196` 视觉 tokens；
    6. 保持默认工具集而非全开 `--caps`：`8,391 → 3,919` tokens。
- **结构快照的视觉盲区**：UI Verify（2026-11-03）指出，按钮颜色变更后无障碍快照字节级完全一致，结构树不能替代视觉/像素回归。

### 1.2 Playwright Test Agents（Planner / Generator / Healer）与假绿风险

- **版本演进（v1.56 → v1.64）**：
  - [Playwright 官方文档](https://playwright.dev/docs/test-agents) 与 [Robonito 2026-11-22 核查](https://robonito.com/blog/post/playwright-test-agents/)：通过 `npx playwright init-agents --loop=claude|vscode|codex|opencode` 生成 Planner / Generator / Healer 三个 Agent 定义；`1.59` 新增 `npx playwright test --debug=cli`、`npx playwright trace` 与 agentic video receipts；`1.62` 内置 `npx playwright mcp` 与 `npx playwright cli`；`1.64` 默认支持 WebMCP。
- **Healer 掩盖真 Bug 的机制（“easy always green model”）**：
  - 官方契约规定 Healer 在重放失败测试后，会修改定位器/等待/断言直到通过，或在“认为功能损坏”时直接标记 `test.skip()` / `test.fixme()`。
  - 若缺乏人工评审与差异门禁，Healer 会把两类本质不同的失败混为一谈：
    - **合法自愈**：按钮文案从 `Apply` 改为 `Redeem`，更新定位器并保留原业务断言。
    - **假绿掩盖**：折扣码不再减价时，将断言预期从 `$108.00` 改成 `$120.00`、删除 `expect(...)`、加入 `test.skip`/`test.fixme`、删掉 `pageerror`/`console.error` 监听、或用 `try/catch` 吞掉断言失败。
  - 核心分工原则：**Reasoning owns the path, verification owns the verdict**（Agent 负责探索路径与定位器，确定性规格与不可弱化的断言掌握裁决权）。

## 2. 本仓落地实验与可复验门禁

本轮在 `experiments/browser-verify-token-and-healer-gate/` 落地零依赖 Python 标准库门禁 `check_browser_verify_gate.py`，提供三项离线能力：

1. **浏览器验收上下文与重放复利预算模型（`--budget`）**：对比旧版内联快照 MCP (`<=0.0.68`)、新版文件链接定向 MCP (`>=0.0.69`)、裸 CLI+`grep` 与 CLI+Skill 在不同步数、工具延迟加载与缓存命中率下的峰值上下文与累计处理 token。
2. **Healer PR Diff / 测试脚本反假绿静态门禁（`--audit-diff` / `--audit-spec`）**：放行纯定位器自愈，阻断新增 `test.skip`/`test.fixme`/`test.fail`、净删减 `expect` 断言、将严格值断言弱化为存在性断言、篡改金额/数值预期、静音 `pageerror`/`console.error` 或 `try/catch` 吞断言、以及 `waitForTimeout` / `{ force: true }` 遮掩竞争条件。
3. **`.mcp.json` 上下文膨胀审计（`--audit-mcp-config`）**：拦截旧版 `<=0.0.68` 未升级配置、缺失 `--isolated`、`--caps all` 全量工具加载及未配置 `--image-responses omit` 的高税配置。

## 3. 适用边界与「未验证」项

- **适用边界**：
  - 离线静态门禁可零成本嵌入本地 pre-commit 或 CI PR 检查，强制区分“定位器更新”与“业务断言弱化/跳过”，并提前拦截 `.mcp.json` 已知高税配置。
  - 若业务变更本就需要更新预期金额或文案，门禁会触发阻断以要求人工在 PR 中核对 `specs/` 需求文档后显式放行（设计目标即是“禁止无审静默变绿”）。
- **明确标为「未验证」的内容**：
  - **未验证**：本机未执行真实云端 LLM（Claude Code / Codex / OpenCode）调用 `@playwright/mcp@0.0.85` 与 `@playwright/cli@0.1.24` 的实时配对账单实测；文中所引 token 与美元数字均来自 UI Verify（2026-11-06，单任务小样本）与 TestDino（2026-11-20，单短流程、`opencode/big-pickle` 每工具 2 轮、`o200k_base` 估算）一手报告，不可直接外推为所有团队的固定常数。
  - **未验证**：未在真实生产 Web 应用上运行 Playwright Test Agents Healer 的在线自愈实验，离线门禁仅覆盖基于 AST/词法模式可检出的测试代码与 diff 反模式，无法替代人工对照 `specs/` 业务规格评审语义等价性。

## 4. 参考来源

- Microsoft `playwright-cli` README：<https://github.com/microsoft/playwright-cli>
- Microsoft `playwright-mcp` README：<https://github.com/microsoft/playwright-mcp>
- Igor Luchenkov (UI Verify, 2026-11-06)：[Playwright CLI vs MCP: what actually costs tokens](https://uiverify.ai/blog/playwright-cli-vs-mcp)
- Pratik Patel (TestDino, 2026-11-20)：[Playwright MCP Token Cost: Real 2026 Numbers and Fixes](https://testdino.com/blog/playwright-mcp-token-cost)
- Playwright 官方文档：[Playwright Test Agents](https://playwright.dev/docs/test-agents)
- Aslam Khan (Robonito, 2026-11-22)：[Playwright Test Agents: Planner, Generator & Healer (2026)](https://robonito.com/blog/post/playwright-test-agents/)
