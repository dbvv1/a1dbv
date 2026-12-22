# 浏览器多阶段验证与 Canvas/WebGL2 帧探针模板实测记录

**结论**：直接抽取 `docs/23-browser-verification.md` 中的 TypeScript 多阶段测试模板在 Node v22 原生 TypeScript harness + 本地真实 HTTP 服务上做修改前后对照实测，原模板仅通过 **6/10**（任务套件 A 2/6 + 边界套件 B 4/4，用时 `2.19s`），暴露 4 处真实缺陷（`click()` 后未等异步响应即断言 `faultHits`、仅采样左上角 `32×32` 误杀居中主体画布、`Set` 宽泛豁免所有 `>=400` 放过意外 `500`、遗漏网络级 `requestfailed`）；将 4 项修复写回 `docs/23-browser-verification.md` 后复测 **10/10**（套件 A 6/6 + 套件 B 4/4，用时 `2.39s`，返工 `0` 次）。
**证据分层与适用边界**：本记录属于**本地模板实测（Node v22 `--experimental-strip-types` + 本地真实 `http.createServer`）**；本仓未安装 `@playwright/test` 与 Chromium，真实浏览器 WebGL2 帧缓冲与 `preserveDrawingBuffer` 行为标为**未验证**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 读者入口与实验条件

- **读者入口**：`docs/23-browser-verification.md`「Playwright 多阶段端到端与 Canvas／WebGL2 帧探针完整模板（TypeScript）」段落。
- **抽取方式**：脚本从 Markdown 原文逐字抽取 `typescript` 代码块（修改前 138 行 / 6158 字节；修改后 160 行 / 7242 字节），仅替换 `@playwright/test` 导入为遵循 Playwright 异步语义的本地 `Page`/`Route`/`Locator`/`expect` harness，并对接本地真实 `http.createServer`（`/viewer`、`/assets/app-bundle*.js`、`/favicon.ico`）。
- **运行环境**：Node `v22.23.2`（`--experimental-strip-types`）；未安装全局 `tsc` 或 `@playwright/test`，未借用任何外部游戏仓或私有配置。

## 2. 修改前后对照结果（Suite A + Suite B）

| 编号 | 套件 | 场景描述 | 预期行为 | 修改前（Before） | 修改后（After） |
| --- | --- | --- | --- | --- | --- |
| T1 | A | 点击「保存视口标注」后延迟 25ms 异步发出 `POST /api/annotations` | 等待 503 响应后通过 | **FAIL**（`Expected 1, got 0`，同步竞态） | **PASS** |
| T2 | A | 健康 `640×360` 居中主体画布（左上角 `32×32` 为纯色暗灰天空） | 全视口探针放行 | **FAIL**（`nonBlack=1024,variance=0.00`，角落误杀） | **PASS** |
| T3 | A | `/api/annotations` 豁免 503 期间实际返回意外 HTTP `500` | 捕获意外 `500` 并失败 | **FAIL**（误判 PASS，`Set` 放过所有 `>=400`） | **PASS**（捕获 `Expected 503, got 500`） |
| T4 | A | `/api/telemetry` 触发网络级 `requestfailed`（`net::ERR_CONNECTION_REFUSED`，无 HTTP 响应） | 捕获断网/拒绝连接并失败 | **FAIL**（误判 PASS，未监听 `requestfailed`） | **PASS**（捕获 `FAILED POST ... ERR_CONNECTION_REFUSED`） |
| T5 | A | 真纯色/空白 `640×360` 画布 | 探针必须拦截（无假绿） | **PASS**（捕获 `variance=0.00`） | **PASS**（捕获 `variance=0.00`） |
| T6 | A | 完整四阶段生命周期（本地真实 HTTP 服务） | 全流程通过 | **PASS** | **PASS** |
| B1 | B | WebGL2 `isContextLost() === true` | 捕获上下文丢失并失败 | **PASS** | **PASS** |
| B2 | B | 主线程 `LongTask = 240ms > 200ms` | 捕获长任务超限并失败 | **PASS** | **PASS** |
| B3 | B | `data:`/`blob:` 响应 + `/favicon.ico` 404 | 非 HTTP 协议不报错且捕获 404 | **PASS** | **PASS** |
| B4 | B | Node v22 `--experimental-strip-types` 原生解析执行 | 零语法/运行错误 | **PASS** | **PASS** |

- **汇总**：修改前 `2/6 + 4/4 = 6/10`（用时 `2.19s`）→ 修改后 `6/6 + 4/4 = 10/10`（用时 `2.39s`，0 次返工）。

## 3. 写回读者入口的 4 项有效改法

1. **消除点击后异步竞态**：在点击「保存视口标注」与「重试保存」前注册 `page.waitForResponse(...)`，等待实际响应返回后再断言状态码、`faultHits === 1` 与 UI 提示，避免 `click()` 先于异步 `fetch` 完成导致的假红。
2. **全视口均匀步长网格采样**：改为读取完整画布像素并按 `stepX = Math.max(1, Math.floor(w / 32))`、`stepY = Math.max(1, Math.floor(h / 32))` 在全视口均匀采样约 1024 点，既避免左上角纯色背景误杀居中主体，也保持对真纯色/黑屏画布的拦截力。
3. **按精确状态码豁免故障路径**：将 `allowExpected503Paths: Set<string>` 改为 `expectedFaults: Map<string, number>`，仅豁免与预期状态码完全一致的响应（如 `503`），防止同路径上的意外 `500`/`404` 被静默吞掉。
4. **补齐网络级失败监听与非 HTTP URL 守卫**：在 `attachRuntimeGuards` 中增加 `page.on('requestfailed', ...)` 捕获无 HTTP 响应的网络故障，并对 `response` 监听器忽略 `data:`/`blob:` 等非 `http(s)://` URL。

## 4. 适用边界与未覆盖项

- **已验证范围**：TypeScript 模板逻辑、四阶段闸门编排、全视口像素方差计算、精确状态码守卫、`requestfailed` 捕获与本地 HTTP 交互。
- **未验证范围**：真实 Chromium 浏览器、真实 Service Worker 绕过行为、真实 GPU 驱动下的 WebGL2 `preserveDrawingBuffer` 行为，以及跨仓/真实前端项目的外部采用（当前**他仓采用 = 0**，需在已安装 Playwright 的真实前端项目中复测后才能计入外部采用）。
