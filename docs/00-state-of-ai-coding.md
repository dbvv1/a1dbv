# 00 · AI Coding 现状总览（2026-12）

> 评级与证据标签定义见 [docs/README](README.md#评级与证据体系)；近 4 周新工具快照、版本追踪与实跑记录见 [13 前沿雷达](13-frontier-radar.md)。

## 30 秒结论

- **✅ 默认做法**：把**带确定性验收条件的端到端任务**交给 Agent，在受控沙盒与真实运行反馈（编译器、测试套件、浏览器 DOM／帧率探针、结构化日志）构成的 **Harness** 中连续实现并自验；人类把注意力集中在**业务价值取舍、跨端／下游兼容契约、高危权限签收与真实感官体验**上，不再逐行陪写代码。
- **⛔ 反模式与撤回条件**：严禁在缺乏运行反馈与回归基线时盲目扩大自主时长或并发 Agent 数量（只会加速产出难以排查的 AI Slop）；严禁让 Agent 为求测试变绿自行放宽验收比较器或修改权限语义；当缓存命中率异常跌破阈值、同一错误反复打转或子 Agent 协调开销超过单线程直做时，立即收缩回单会话 + 最小确定性门禁。

| 你现在要决定什么 | 2026-12 默认起点 | 何时调整或由人接管 |
|---|---|---|
| 一次交多大的任务与用什么底座 | 交完整可验收单元；20 分钟内用原生 CLI，如 Codex `0.175` / Claude Code `2.1.340`，跨小时或过夜切波次沙盒／云工作树（[20](20-codex-long-horizon.md)） | 目标行为无法自动观测、返工连续 2 轮不收敛或外部副作用不明时，补齐反馈探针并收紧单波次范围 |
| 怎样配置模型与并行编排 | 日常主力模型中档推理起步，跨文件质量审查单升 `high`（[02](02-models-and-cost.md)）；沿用宿主原生按需委派 | 仅在调查上下文严重污染主线程或写入目录完全正交时显式拆多 Worktree，计入归并核查成本（[08](08-multi-agent.md)） |
| 人类在哪一步必须介入裁决 | 事前锁死不可退步契约与隔离边界；事后用真实消费者／真机试玩接收产物 | 一旦修绿测试需要更改公开 API 契约、权限语义、数据迁移兼容或主观交互手感，立即由人接管该判断，裁定后再恢复自动推进 |

**依据**：官方文档、工程博客、实证论文与本仓夹具交叉核对（各节出处列于节末）；核实基线 **2026-12-08**。

<a id="1-格局从补全到agent-舰队"></a>
<a id="1-当前最高水平年初与-10-月到底变了什么"></a>

## 1. 代际跃迁：从「同步聊天改代码」到「Harness 工程与异步沙盒舰队」

**2026 年底决定交付上限的已不再是“在聊天框里多写几句提示词”，而是围绕模型构建的确定性执行支架（Harness Engineering）：隔离沙盒、可编程环境反馈、版本绑定回执与按风险分层的接收流水线。**

从 2023 年的光标补全到 2026 年 12 月的常驻／波次沙盒舰队，软件工程的人机分工完成了四次结构性迁移：

```mermaid
flowchart LR
  G1["2023-2024: 同步副驾 (IDE 补全 / 聊天贴代码)"] --> G2["2025: 终端单线程 Agent (CLI 读写 + MCP + Skills)"]
  G2 --> G3["2026 上半年: 编排与分类器审批 (Auto Mode / 多工作树)"]
  G3 --> G4["2026-12: Harness 工程与异步沙盒舰队 (确定性门禁 + 云端定时波次 + 按风险签收)"]
```

对照 2026 年初前沿探索、秋季过渡与 **2026-12-08** 核实的生产基线，五个核心维度的实质变化如下：

| 维度 | 2026 年初前沿 | 2026 年 8–10 月演进 | 2026-12 生产基线与当前选择 |
|---|---|---|---|
| **核心工程重心** | OpenAI 2-11 提出 *Humans steer, agents execute*，初步强调日志与 UI 反馈 | Claude Code 团队 10-15 将验证、风险分层评审与灰度回滚打通 | **Harness Engineering 成为共识**：成败取决于启动脚本统一性、测试基线防伪绿、浏览器／引擎探针回传及精确到 Git Tree SHA 的回执（[20](20-codex-long-horizon.md)） |
| **执行形态与生命周期** | 本机终端长会话或早期云端单次任务；定时自动化需自建 Cron + 脚本 | 持久宿主（VS Code Agent Host）解耦窗口；Willison 过夜单轮迁移 Three.js | **本地持久宿主 + 托管异步舰队成熟**：`codex exec --cloud`、[Claude Cloud Scheduled Tasks](https://nickspisak.com/blog/claude-schedules-vs-routines)（原 Routines）与 Managed Agents、[GitHub Agentic Workflows GA](https://www.infoq.com/news/2026/11/github-agentic-workflows-ga/)、[OpenHands Teams `v1.51.0`](https://www.openhands.dev/blog/automating-cve-remediation-with-openhands) 实现事件／定时触发提 PR |
| **并行与子 Agent 策略** | Cursor 1-14 尝试数百并发与固定 Planner／Worker／Judge 角色树 | Cursor 9-23 撤除强推探索子 Agent 的系统提示以降低无效 token 膨胀 | **拒绝形式化角色堆砌**：默认单主线 + 窄工具；仅在独立模块并行写入（Git Worktree）或高噪检索隔离时按需派生，串行整合验收（[08](08-multi-agent.md)） |
| **权限与安全防线** | 人工逐步点 Yes，或高危全开 `--yolo` | Auto Mode 双级安全分类器上线；同时暴露 ZIP 同名模块劫持等绕过链 | **环境硬隔离优先于分类器服从**：分类器，如 Claude Code `v2.1.340` 强制拦截高危浏览器 MCP 动作，叠加上层 OS 沙盒／容器／MicroVM 出口防火墙与收口批量签收（[06](06-hooks-and-guardrails.md)、[10](10-security.md)） |
| **模型、协议与客户端格局** | GPT-5.2／Opus 4.6；客户端各自私有插件与编辑器强绑定 | GPT-6.1／Opus 5.5；MCP 与 `AGENTS.md` 普及 | **主力推进至 GPT-6.2 Sol／Astra、Claude Opus 5.5／Sonnet 5.5／Fable 5.2、Gemini 4 Hydrogen／Neon／Carbon**；IDE 市场重洗牌：Cursor 更名 **Grok Build** 并续签 OpenAI `6.2-astra` 供模、Windsurf 并入 **Devin Desktop**、Roo Code 停更下架；[ACP 协议](https://agentclientprotocol.com/protocol/v1/session-setup)与 [MCP `2026-07-28` GA](https://blog.modelcontextprotocol.io/posts/2026-07-28/) 解耦编辑器与 Harness |

### 1.1 历史代际坐标（2023–2026-12）

```text
2023        补全 / 聊天问答      Copilot 行级补全、ChatGPT 复制粘贴片段
2024        IDE 内单窗 Agent     Cursor Composer、Copilot Edits（绑定编辑器活动窗口）
2025        终端主权 Agent       Claude Code、Codex CLI、Gemini CLI；MCP 与 Agent Skills 确立
2026 上半年 分类器与多树编排     Auto Mode / Auto-review 审批分类器、Git Worktree 并行、开放规范移交 AAIF
2026-12     常驻与异步沙盒舰队   Harness 工程体系化；Codex Cloud / Claude Scheduled Tasks & Managed Agents /
                                GitHub Agentic Workflows GA / OpenHands CVE 工厂；ACP 协议彻底解耦 UI 与运行时
```

### 1.2 Harness Engineering 的四条确定性反馈回路与仓库基线配置

为什么同一款前沿模型（如 GPT-6.2 Sol 或 Claude Opus 5.5）在两个团队手里跑出截然相反的交付率？差距不在提示词修辞，而在仓库是否向 Agent 暴露了以下四层**无歧义、低噪声、不可伪造**的闭环信号：

1. **毫秒级静态与架构契约回路**：
   - 利用编译器、严格类型检查，如 `tsc --noEmit`、`mypy --strict`、`cargo check`，在落盘当轮直接拍回幻觉 API；
   - 配合窄边界架构检查器，如 [06 §2 Otari 架构依赖检查](06-hooks-and-guardrails.md#otari-architecture-feedback)或 [Griffe Python API 兼容差量](09-review-and-quality.md#griffe-api-feedback)，防止 Agent 为图省事引入跨层循环依赖或破坏公开函数签名。
2. **防伪绿的行为与变异测试回路**：
   - 不仅检查退出码为 `0`，还必须强制断言**实际执行用例总数不低于基线、禁止 `skip` 豁免**；
   - 对关键修复行叠加差分覆盖率（[`diff-cover --fail-under=90`](https://github.com/Bachmann1234/diff_cover)）与靶向变异测试（[`mutmut 3.8.0`](https://github.com/boxed/mutmut/blob/3.8.0/README.rst)），堵死“写无断言空测试混过行覆盖率”的奖励劫持路径。
3. **真实运行时与客户端渲染探针回路**：
   - 对 Web／桌面／游戏工程，用单一幂等启动脚本拉起本地服务（参照 [Cursor 云环境统一启动入口复盘](https://cursor.com/blog/cloud-agent-environment)）；
   - 通过 Playwright CLI、Chrome DevTools 离线堆分析或引擎无头批处理回传真实 DOM 布局、控制台异常与帧耗时（详见 [23 浏览器验证](23-browser-verification.md)）。
4. **单入口离线门禁与跨客户端配置基线**：
   - 将上述检查收敛为仓库根目录一条零交互、每阶段带超时进程组清理的标准命令，如本仓 `python3 scripts/check_offline.py`，并在 `.codex/config.toml` 等项目配置中固化受控沙盒与角色分档，消除本地自验与远端 CI 的口径分裂：

```bash
#!/usr/bin/env bash
# 供 Agent 波次自验与 CI 共用的最小单入口门禁范式（严拒 0 用例、skip/todo 豁免或未跟踪冲突标记／尾随空白）
set -euo pipefail

top=$(git rev-parse --show-toplevel)
tmp_dir=$(mktemp -d); trap 'rm -rf "$tmp_dir"' EXIT
GIT_INDEX_FILE="$tmp_dir/index" git -C "$top" read-tree HEAD
GIT_INDEX_FILE="$tmp_dir/index" git -C "$top" add -A -- . \
  ':(glob,exclude)**/node_modules/**' ':(glob,exclude)**/.venv/**' ':(glob,exclude)**/__pycache__/**' \
  ':(glob,exclude)**/*.pyc' ':(glob,exclude)**/*.pyo' ':(glob,exclude)**/.svelte-kit/**' \
  ':(glob,exclude)**/.turbo/**' ':(glob,exclude)**/.next/**' ':(glob,exclude)**/.cache/**'
check_ws() {
  local out line rel_f rest ln real_err="" skip_plus=0
  out="$("$@")" && return 0
  while IFS= read -r line; do
    line="${line%$'\r'}"
    if [ "$skip_plus" -eq 1 ]; then
      skip_plus=0
      case "$line" in +*) continue ;; esac
    fi
    case "$line" in
      *.md:*": leftover conflict marker"|*.rst:*": leftover conflict marker")
        rel_f="${line%%:*}"; rest="${line#*:}"; ln="${rest%%:*}"
        if sed -n "${ln}p" "$top/$rel_f" 2>/dev/null | tr -d '\r' | grep -Eq '^={7,}$' \
           && ! grep -Eq '^(<{7}( |$)|\|{7}( |$)|>{7}( |$))' "$top/$rel_f" 2>/dev/null; then
          skip_plus=1; continue
        fi ;;
    esac
    [ -n "$line" ] && real_err="${real_err}${line}"$'\n'
  done <<< "$out"
  [ -z "$real_err" ] || { printf '%s' "$real_err" >&2; exit 2; }
}
GIT_INDEX_FILE="$tmp_dir/index" check_ws git -C "$top" diff --cached --check HEAD
check_ws git -C "$top" diff --check
check_ws git -C "$top" diff --cached --check
test_out=$(eval "${TEST_CMD:-pytest -q --strict-markers -W error}" 2>&1) || { printf '%s\n' "$test_out" >&2; exit 1; }
printf '%s\n' "$test_out"
if printf '%s\n' "$test_out" | grep -Eiq '(Ran 0 tests|collected 0 items|no tests? (files? )?(found|ran)|(^|[[:space:]])[#ℹ][[:space:]]*tests[[:space:]]+0([[:space:]]|$)|(^|[[:space:]])[#ℹ][[:space:]]*(skipped|todo|cancelled)[[:space:]]+[1-9]|skipped=[1-9]|[1-9][0-9]* (skipped|todo))'; then
  echo "gate blocked: zero, skipped, or todo tests detected" >&2; exit 1
fi
cov_xml="${COVERAGE_XML:-coverage.xml}"
if [ -f "$cov_xml" ] || [ "${REQUIRE_DIFF_COVER:-0}" = "1" ]; then
  command -v diff-cover >/dev/null 2>&1 && [ -f "$cov_xml" ] || { echo "gate blocked: missing diff-cover or $cov_xml" >&2; exit 1; }
  diff_base="${DIFF_BASE:-$(git -C "$top" rev-parse --verify -q origin/main >/dev/null && echo origin/main || echo HEAD)}"
  diff-cover "$cov_xml" --compare-branch="$diff_base" --fail-under="${DIFF_COVER_MIN:-85}"
fi
```

配套的仓库级 `.codex/config.toml` 最小安全与角色分档基线；注意 CLI `0.149+` 已移除旧 `untrusted` 枚举，保留会导致启动失败：

```toml
model = "gpt-6.2-sol"
sandbox_mode = "workspace-write"
approval_policy = "on-request"
project_doc_max_bytes = 32768
project_doc_fallback_filenames = ["CLAUDE.md"]

[profiles.deep-review]
model = "gpt-6.2-astra"
model_reasoning_effort = "high"
sandbox_mode = "read-only"
```

**依据**：OpenAI [Harness](https://openai.com/index/harness-engineering/)、[供模](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)；Anthropic [Review](https://claude.dev/blog/solving-code-review-at-anthropic/)、[Employment](https://www.anthropic.com/research/employment-at-anthropic)、[`v2.1.340`](https://code.claude.com/docs/en/changelog)；Cursor [Scaling](https://cursor.com/blog/scaling-agents)、[Cloud](https://cursor.com/blog/cloud-agent-environment)、[Tokens](https://cursor.com/blog/improved-token-efficiency)；[Workflows GA](https://www.infoq.com/news/2026/11/github-agentic-workflows-ga/)；Willison [8-7](https://simonwillison.net/2026/Aug/7/moonlight-mayhem/)、[10-20](https://simonwillison.net/2026/Oct/20/battledrones/)（核实 2026-12-08）。

## 2. 2026-12 任务自主度与人类接管边界矩阵

**“能不能无人值守”不取决于代码行数，而取决于目标行为的可判定性（Verifiability）与外部副作用的可逆性（Reversibility）。** 盲目把需要主观体验或跨端契约裁决的任务扔进过夜队列，产出的只是通过了浅层语法检查的废案。

```mermaid
flowchart TD
  Task["待交付工程任务"] --> Verifiable{"目标行为能否由确定性脚本 / 探针 100% 判定?"}
  Verifiable -->|"能 (编译 / 单测 / CVE 扫描 / 基准对账)"| SideEffect{"是否改动公开契约、权限语义或生产持久化数据?"}
  SideEffect -->|"否 (模块内实现 / 补回归 / 升级兼容补丁)"| Auto90["90%+ 无人值守闭环: 沙盒波次自验 -> 交回受检 Tree SHA 与精简 Diff"]
  SideEffect -->|"是 (API 破坏性变更 / 鉴权规则 / DB Schema)"| ContractGate["契约前置裁决: 人先锁死正反样例与迁移边界 -> Agent 自主实现 -> 人审签收"]
  Verifiable -->|"否 (UI 视觉层次 / 游戏手感 / 开放业务取舍)"| HumanLoop["短周期可体验原型: Agent 交付可运行构建与截图探针 -> 真人试玩拍板方向"]
```

下表给出截至 2026-12 六类典型工程任务的真实自主水位与强制接管红线：

| 工程任务类别 | 2026-12 自主闭环水位 | 必需的确定性反馈源 | 人类强制裁决边界（不可下放给 LLM Judge） | 常见伪完成陷阱 |
|---|---|---|---|---|
| **1. 确定性 CVE 修复、依赖小版本升级与补充回归测试** | ✅ **90%+ 无人值守**（可挂定时／事件队列自动提 PR） | Trivy／Grype 漏洞复扫、锁文件一致性、全量既有单测 + 变异测试（如 `mutmut`） | 传递依赖许可证变更（如 GPL 传染）、主版本弃用功能替代路线；参照 [OpenHands CVE 工厂](https://www.openhands.dev/blog/automating-cve-remediation-with-openhands)与 [Shopify River](https://shopify.engineering/river-vulnerability-remediation) | 靠加 `ignore` 屏蔽扫描告警，或新增测试只测 Mock 未调真实入口 |
| **2. 既定架构下的功能模块、CLI 工具与确定性 Bug 修复** | ✅ **80%–90% 单波次自主** | 原故障复现脚本（修前必败 → 修后必过 → 撤回补丁再败）、类型检查与边界负例 | 异常错误码对外语义、未在文档写明的隐式历史兼容行为 | 只修报错表面分支、吞掉异常返回默认值，或测试数为 `0` 却退出 `0` |
| **3. 跨模块重构、SDK／运行时升级与跨端移植** | 🧪 **60%–75% 分波次半自主** | 行为关系比较器（允许 UUID／时间戳自然变化，强校验实体与事件拓扑）、双端回放夹具 | **哪些行为差异允许等价忽略、哪些属于回归故障**；下游消费者灰度顺序 | 为求回放变绿擅自放宽比较器规则，把真实业务数据差异一并吞掉 |
| **4. 前端 UI 交互、Web3D 渲染与独立游戏玩法系统** | 🧪 **40%–60% 需真机感官闭环** | Playwright 真实浏览器路径、帧时／DrawCall 探针、引擎无头编译与状态断言（[23](23-browser-verification.md)） | **视觉层次美感、操作响应延迟、镜头舒适度与核心乐趣**；如 Battle Drones 音频联机引发听觉不适，需真人试玩后改走网络联机 | Headless DOM 断言全绿但真实 Chrome 布局遮挡，或切 WebGPU 导致回退帧时翻倍 |
| **5. 数据库 Schema 迁移、计费账务与权限／鉴权逻辑** | 👀 **仅限本地生成草案与回滚演练** | 临时容器内「旧库灌仿真数据 → 跑 Up 迁移 → 旧版应用读写兼容 → 跑 Down 回滚」闭环 | **双写过渡窗口、大表锁表风险、权限放行范围与幂等对账键设计**；严禁授予无人值守生产写凭据 | 迁移脚本在空库秒过，遇存量脏数据或百万行索引重建直接锁死线上库 |
| **6. 陌生技术栈选型与开放式产品架构设计** | 👀 **辅助侦察（只交带证据的对比表）** | 固定 Commit 源码核查、最小可运行 PoC 基准实测、许可证与维护活跃度硬核查（[25](25-ai-exploration.md)） | **问题定义、长期维护成本承受力与业务路线拍板** | 把搜索高赞软文、已归档停更项目（如 Roo Code）或多 Agent 互相附和当成工程最优解 |

<a id="整轮自主实现在哪一步接管"></a>

### 2.1 案例深剖：整轮自主升级遇阻时，接管“契约裁决”而非接管“敲代码”

**✅ Agent 负责把代码修到满足契约；一旦修绿测试需要改动等价标准或权限语义，人只接管这一条标准裁决，裁定后交回 Agent 继续自动跑完。**

VS Code 仓库升级 Copilot SDK 的三条连续公开 PR 清晰展示了这一分界：

| 演进阶段 | 公开 PR 结果 | 可直接复用的工程动作 |
|---|---|---|
| 1. 自动升包并自修至门禁拦截点 | `preview.1` 自动 PR `#341830` 遭遇权限回放差异，流水线停机保留现场，未强行合入 | 保留可恢复候选与完整失败诊断；遇权限语义差异先停步，绝不自动削弱门禁 |
| 2. 人类仅针对争议边界下达契约裁决 | PR `#341861` 确认“路径分隔符 `/` 与 `\` 可归一化等价，但正文转义差异必须保留报错” | 将可忽略差异与**必须失败的负例样本**一并写入比较器，交回 Agent 完成窄路径适配 |
| 3. 下一版本恢复全自动推进 | `preview.2` 的 PR `#341922` 在新比较器下自动完成修复与产品构建，人审直接合入 | 争议消除后立即恢复原门禁下的自动流水线，不退化回手工逐行代写 |

Shopify 的 [Shop 原生迁移（2026-09-10）](https://shopify.engineering/shop-app-migration) 与 [Helix 检查点流水线](https://shopify.engineering/helix) 印证了同一工程铁律：**可忽略差异（如动态时间戳、随机页面 UUID）必须在实现前连同负例写进确定性比较器**，同时强锁旧用户登录态、通知与埋点事件拓扑关系；Stephen Toub 的 [Copilot Runtime Rust 迁移复盘](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/) 同样由工程师持续把控 API 设计与消费者兼容边界，绝不允许模型用删减边缘接口的方式换取编译通过。

**依据**：[Shop 原生迁移](https://shopify.engineering/shop-app-migration)、[Shopify Helix](https://shopify.engineering/helix)、[Copilot Runtime 迁移](https://github.blog/ai-and-ml/generative-ai/migrating-the-github-copilot-runtime-to-rust-using-copilot/)、VS Code Copilot SDK 升级链及本仓 [整轮交付与争议接管研究](research/2026-10-12-long-task-evidence.md#p61整轮交付与争议接管)；核实 2026-12-08。

## 3. 多模型协作经济学：缓存命中率、验证器 ROI 与返工税核算

**2026 年底团队 AI 账单失控，90% 以上不源于主力模型单价高，而源于「前缀缓存击穿、无收益子 Agent 扇出、以及省掉验证器导致的多轮返工税」。**

### 3.1 提示缓存命中率（Cache Hit Rate）是第一成本生命线

在多步工具调用循环中，每一轮都会重发系统提示、项目规则（`AGENTS.md`／`CLAUDE.md`）、MCP 工具 Schema 与前序轨迹，输入 token 往往是输出 token 的 **30–80 倍**。主流前沿模型在 2026-12 的缓存读取单价仅为未缓存输入的 **2.5%–10%**——例如 Claude Opus 5.5 输入 `$4/M` vs 缓存读取 `$0.20/M`，Sonnet 5.5 输入 `$2/M` vs 缓存读取 `$0.10/M`，Gemini 4 系列提供 95% 隐式缓存折扣：

- **生产警戒水位**：GitHub CPO Mario Rodriguez 在 [Code with Claude 2026](https://www.infoq.com/news/2026/05/code-with-claude/) 披露，GitHub 内部将编码 Agent 平台的**缓存命中率目标锁定在 `94%` 以上**；一旦跌至 `70%`，通常直接指向提示词拼装 Bug。
- **三大高频破缓存凶手**：
  1. 在系统提示或根规则头部注入每轮变化的秒级时间戳、随机 Request ID 或动态 Git 状态摘要；
  2. 动态增删或未按固定字典序排列 MCP 工具定义列表，导致工具区之后的所有历史全部重算 KV；
  3. **同一长会话中途频繁跨模型切换**——不同模型家族不共享 KV 缓存前缀，且从 Fable 5.2 降回 Opus 5.5 时旧模型无法复用 `5.2` 专属 thinking 块。本仓收录的 [2026-11-24 插件移植事故](https://dev.to/iliaa/porting-claude-codes-you-should-know-to-codex-and-the-hooks-that-never-ran-2m35) 中，外部冷启动审阅循环因每轮重建前缀，单任务 2,904 次调用直接烧穿 **`79.4M` 未缓存输入 token**。

### 3.2 执行器 + 顾问／高档审查员（Executor + Advisor）的角色分档

全员全程开顶配模型 + `max` effort 既慢又贵；全员降级廉价小模型又会在跨模块约束上频繁返工。2026 下半年经独立团队实测验证的最优拓扑是**按认知瓶颈非对称投喂算力**：
- **Anthropic Advisor 策略**，由 Brad Abrams 在 [Code with Claude 2026](https://www.infoq.com/news/2026/05/code-with-claude/) 发布：由轻量快速模型（如 Haiku 5.5 或 Sonnet 5.5 `medium`）承担高频文件检索、常规代码编辑与测试运行，仅在遇到架构分叉或连续诊断受阻时按需向高阶顾问模型（Opus 5.5／Fable 5.2）发送精简上下文求取决策。
- **Cloudflare 生产分档实证**（[2026-10-19 推理优化复盘](https://blog.cloudflare.com/obsessive-inference-optimization/)）：将协调器维持在 `medium` effort，仅把**跨文件代码质量审查员**单独升至 `high` effort，在不拉长主路径等待的前提下显著提升了真实缺陷检出与采纳率；而 OpenAI 10-14 维护审计对照亦显示，广域间接依赖排查直接用 `GPT-6.2 Astra` 比用低档模型漏检后再人工兜底更合算（完整单价与选档见 [02 模型与成本](02-models-and-cost.md)）。

### 3.3 验证器 ROI 与返工税（Rework Tax）定量对账表

评估一套配置或模型是否“省钱”，严禁只看首轮生成账单，必须按**单次有效接收交付的总成本** $C_{\text{effective}}$ 核算：

$$C_{\text{effective}} = \frac{C_{\text{tokens}} + C_{\text{sandbox}} + T_{\text{review}} \cdot W_{\text{eng}}}{P_{\text{accept}}} + P_{\text{escaped}} \cdot C_{\text{rollback}}$$

其中 $C_{\text{sandbox}}$ 为隔离沙盒与测试运行成本，$T_{\text{review}} \cdot W_{\text{eng}}$ 为工程师审阅与手工补漏工时（按 `$80`/h 计），$P_{\text{accept}}$ 为一次通过真实消费者验收的概率，$P_{\text{escaped}} \cdot C_{\text{rollback}}$ 为伪绿缺陷逃逸后的回滚排障税。以一项中等跨模块修改——40 轮工具循环，累计 `4.0M` 输入 token、`60K` 输出 token——为例，三种真实工程配置的账单结构对比悬殊：

| 协作模式（同为 40 轮跨模块任务） | 提示缓存命中率 | 模型与沙盒直接账单：$C_{\text{tokens}} + C_{\text{sandbox}}$ | 一次验收率 $P_{\text{accept}}$ 与人工审改工时 | 含返工税的单次有效交付总成本 $C_{\text{effective}}$ |
|---|---|---|---|---|
| **A. 破缓存盲目多 Agent 扇出**（冷启动子代理 + 动态前缀抖动，Opus 5.5 级） | `55%`（频繁失效） | 未缓存 `1.8M` × `\$4` + 缓存 `2.2M` × `\$0.20` + 输出 `\$1.20` ≈ **`\$8.84`** | `50%`：子代理上下文割裂致接口失配，人工排查 35 分钟 ≈ `\$46.7` | **`>\$110` / 有效交付**（[社区 35 次对照](https://www.reddit.com/r/ClaudeCode/comments/1xuqnnc/i_tested_anthropics_one_agent_with_skills_beats_a/)亦报告多代理团队成本高 62%、耗时翻倍） |
| **B. 廉价单模型裸奔省掉验证沙盒**（低档小模型直改，不跑集成与浏览器探针） | `92%` | Token 仅 **`\$0.55`**，沙盒 `\$0.00` | `35%`：频繁漏边界与隐式回归，人工返工 40 分钟 ≈ `\$53.3` + 线上回滚税 | **`>\$150` / 有效交付**（表面 API 账单最省，实际工程师时间税最重） |
| **C. 高缓存主线 + 确定性沙盒门禁 + 高档窄审查**：Sonnet `medium` 实现 + 沙盒回归 + 单轮 `high` 审 Diff | **`95%`**（稳态前缀） | 未缓存 `0.2M` × `\$2` + 缓存 `3.8M` × `\$0.10` + 输出 `\$0.60` + 独立高档审阅 `\$0.35` + 容器沙盒 6 分钟 `\$0.01` ≈ **`\$1.74`** | **`88%+`**：伪绿在沙盒内已自修收敛，人工仅花 8 分钟审净 Diff ≈ `\$10.7` | **`≈ \$14.1` / 有效交付**（总有效成本仅为前两者的 **1/8 至 1/10**） |

**结论一目了然**：6 分钟隔离沙盒与确定性测试门禁的算力成本不足 `\$0.02`，却砍掉了 `80%` 以上的人工返工税；**稳住 `>94%` 缓存前缀 + 把确定性验证器做厚，是唯一同时提质又降本的正道。**

**依据**：[InfoQ Code with Claude 2026 实录](https://www.infoq.com/news/2026/05/code-with-claude/)、[Cloudflare 10-19 生产复盘](https://blog.cloudflare.com/obsessive-inference-optimization/)、[OpenAI 10-14 维护复盘](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)、[Fly.io 沙盒费率表](https://fly.io/learn/sprites-vs-e2b-vs-modal-vs-daytona/)及 [02 模型与成本](02-models-and-cost.md)；核实 2026-12-08。

<a id="2-九个关键趋势"></a>

## 4. 从趋势到选型：跨宿主迁移与九大工程核查点

<a id="21-开放格式共享内容分别核对入口-"></a>
<a id="22-插件化按新增能力采用-"></a>
<a id="25-上下文按需取回保留必要指导"></a>
<a id="26-官方接口先核覆盖再接入"></a>

1. **开放格式共享内容，但宿主装载语义绝不假定等价（2.1 / 2.2 / 2.5 / 2.6）**：`AGENTS.md`、Agent Skills（已移交 Linux 基金会 AAIF 治理）、[MCP `2026-07-28` GA](https://blog.modelcontextprotocol.io/posts/2026-07-28/) 与 [ACP v1](https://agentclientprotocol.com/protocol/v1/session-setup) 已实现文件级跨工具复用，但各宿主的**字节预算、目录信任与插件遮蔽**截然不同：
   - Codex 默认 `project_doc_max_bytes = 32768`（36 KiB 实测尾部规则直接被静默截断），且 CLI `0.169.0+` 在未信任目录默认跳过 `.codex/config.toml` 与 `AGENTS.md`；
   - Claude Code 在同目录存在 `CLAUDE.md`／`CLAUDE.local.md` 时对 `AGENTS.md` 的自动合并行为受配置约束；跨端移植插件若在根目录遗留旧 `plugin.json` 遮蔽 `.codex-plugin/plugin.json` 会导致 Hook 静默不触发；
   - 迁移前逐项核对 [03 指令加载规则](03-context-engineering.md#21-各工具的加载规则一手)、[04 MCP 任务覆盖与回读](04-mcp.md#3-按任务选择服务与权限)及 [05 Skill／插件权限语义](05-skills-and-plugins.md#能加载不等于权限语义可移植)；[游戏引擎接入](../domains/game-dev/01-engine-integration.md)遵循同一验收标准。

<a id="23-自主性提升审批与隔离分别判断"></a>
<a id="27-不可信输入可信服务也会返回外部内容"></a>

2. **审批分类器不等于 OS 隔离，可信通道也会带回不可信载荷（2.3 / 2.7）**：
   - Auto Mode 分类器在历史真实“过度执行”集上仍有 `17%` 漏放率，且已被第三方实测构造出“下载 ZIP 后写 Python 脚本被目录内同名 `struct.py` 劫持”的绕过链；
   - 受信任的 GitHub Issue、Sentry 报错堆栈或内部工单 MCP 返回的文本同样可能暗藏提示注入命令——**先用外层沙盒锁死凭据、可写路径与出网域名白名单，再放开自动化审批**（详见 [10 安全](10-security.md)与 [06 护栏](06-hooks-and-guardrails.md)）。

<a id="24-长时任务与多-agent"></a>
<a id="28-从会话到常驻完成与恢复需要证据"></a>

3. **常驻运行不等于持续交付，恢复必须先对账外部副作用（2.4 / 2.8）**：
   - 后台云线程或定时任务跑满数小时只说明消耗了算力，必须绑定 [20 波次 Git Tree SHA 回执与超时只读对账](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)；
   - 并行拆分子 Agent 先核算归并冲突与人审负担（[08 多 Agent](08-multi-agent.md)），需求未知度高时先在 [07 工作流选路](07-workflows.md#5-spec-驱动开发sdd)中决定先做可运行探针还是先锁规格契约。

<a id="29-模型分层与harness-engineering之争"></a>

4. **模型升档与评审叠加均以净有效发现为准（2.9）**：
   - 具体型号与 effort 选路查 [`decisions/model-roles.md`](decisions/model-roles.md)，高频有限选项分流才评估 [决策模型](02-models-and-cost.md#21-新类别决策模型2026-09-起)；
   - 引入跨模型第二意见，如 Claude 写完调 `/codex:adversarial-review`，必须考核**新增有效缺陷发现数 vs 误报排查耗时**，换一家模型不自动消除共享的上下文盲点（详见 [09 评审与质量](09-review-and-quality.md#按风险选择评审层不默认逐层叠加)）。

<a id="5-对个人团队的建议"></a>

## 5. 可直接采用的落地路线图与仓库自检表

1. **第 1 周（打通单入口确定性反馈）**：
   - 保留手头已能跑通测试的主力 CLI，如 Codex `0.175+` 或 Claude Code `2.1.340`，不装任何重型多代理全家桶；
   - 将构建、单测、零跳过断言与空白检查封进一条退出码严格的离线门禁脚本并写入根 `AGENTS.md`／`CLAUDE.md`，按[首页读者地图](../README.md#按目标开始阅读)跑通首个闭环。
2. **第 2–3 周（隔离沙盒与波次无人值守）**：
   - 对超过 20 分钟的多文件任务启用 `git worktree` 隔离写入面，接入 [20 §7.3 的 `unattended_wave_runner.py`](20-codex-long-horizon.md) 锁死 Tree SHA 收据、同错 2 次熔断与 `pending_approvals.jsonl` 批量签收队列；
   - 本地稳定后再将重复巡检（如夜间 CVE 修补、文档死链清理）迁上 `codex exec --cloud` 或 Claude Cloud Scheduled Tasks。
3. **团队规模化推广（控准入，不控个人界面）**：
   - 允许成员按习惯选用纯 CLI、Zed ACP 或 VS Code Agent Host；
   - **在仓库级强制统一离线门禁、敏感信息／个人路径公开扫描（如本仓 `check_public.py`）、停更扩展黑名单（封禁 Roo Code `v3.54.0`）与人类合并责任**；详见 [18 团队落地](18-team-adoption.md)、[`decisions/tool-adoption.md`](decisions/tool-adoption.md) 与 [14 深度分析](14-synthesis.md)。

**2026-12 仓库 Harness 就绪度五项自检表（缺哪项先补哪项，不急着换模型）：**

| 自检项 | 合格判据 | 未达标时的典型症状 |
|---|---|---|
| 单入口离线门禁 | 一条命令 `<=120s` 跑完静态检查与核心单测，且 `0` 测试或 `skip` 强制非零退出 | Agent 口头宣布修复完成，合入后 CI 立即挂红 |
| 根指令体积与信任 | `AGENTS.md`／`CLAUDE.md` `<24 KiB`（留足子目录余量），无动态时间戳破缓存 | 尾部安全红线被 32 KiB 预算静默截断，或缓存命中率跌破 `70%` |
| 沙盒与出网边界 | 免审批运行置于 OS 沙盒／容器／MicroVM 内，生产写凭据物理剥离 | 误执行未审查脚本污染宿主机或触发间接提示注入外泄 |
| 版本绑定回执 | 验收结果绑定隔离临时索引 `GIT_INDEX_FILE` + `git add -A` + `git write-tree` 的 40 位全工作树 Tree SHA（勿跑裸 `git write-tree`，详见[双仓实测](research/2026-12-13-git-write-tree-receipt-false-green-oss-trial.md)），Rebase 后旧绿灯自动作废 | 跑裸 `git write-tree` 或仅记时间戳，测试跑绿后未暂存顺手改坏代码或遗留未跟踪文件仍带绿灯合入 |
| 停更与高危组件清退 | 已清退 `RooVeterinaryInc.roo-cline`（`v3.54.0`）并升级 `openhands-workspace >= 1.52.0` | 驻留无补丁高权限扩展或暴露本地全网卡未授权容器端口 |

**后台异步编码 Agent（云端 VM）就绪度与交接补核（2026-12-12）**：截至 2026-09 已有 **>40% PR 由 Agent 起草**，高采用团队 **PR 体积增 +154%、评审耗时增 +91%**，瓶颈转向评审与验证。主流平台——Devin / Claude Code Cloud / Codex Cloud / Cursor / Copilot / Factory / OpenHands / Amp Orbs；**Google Jules 于 2026-11-11 只读、2026-12-31 停服**——共识是**仓库就绪度胜过模型 IQ**：
补齐锁文件或环境快照（Monorepo 子包上溯根锁与根测试入口，零依赖标准库包除外）、根到子包累计 `AGENTS.md <= 16 KiB`、出口代理与 `${env:...}`/`${input:...}` 凭据隔离，并强制异步 PR 附改前复现、Tree SHA 非零用例收据（兼容 `--scope` 子包边界）、体量红线与非发起人审批。本地自检见 [`check_async_readiness_and_handoff.py`](../experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py)（**云端 VM 在线合并率标「未验证」**）。

**依据（异步就绪度补核）**：[GitHub Octoverse 2026（2026-10-28）](https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/)、[Faros AI 报告](https://www.faros.ai/blog/ai-software-engineering)、[AgentsCamp 2026-12-04 横向核查](https://agentscamp.com/guides/comparisons/best-background-async-coding-agents-2026)、[离线核查](research/2026-12-12-async-coding-agent-readiness-and-pr-handoff-audit.md)与[Monorepo 五仓实测](research/2026-12-18-monorepo-readiness-harness-cache-and-trace-oss-trial.md)；核实 2026-12-12。

## 6. 核心争议（看清证据边界再站队）

| 争议焦点 | 乐观方证据 | 审慎／反方证据 | 本仓库实证判断 |
|---|---|---|---|
| **AI Coding 真实净提效幅度** | METR 2026 问卷中技术人员自报价值提升 `1.4–2x`；前沿个体借助异步队列同步推进多项目 | METR 2025 RCT 显示资深开发者在熟悉大仓慢 `19%` 却主观误判快 `20%`；[METR 2026-02 后续更新](https://metr.org/blog/2026-02-24-uplift-update/)虽见提速点估计，但因样本选择偏差与计时口径问题明确警示幅度不可外推 | 提效高度依赖**验证自动化程度与仓库模块解耦度**；无确定性门禁的大仓盲目铺开常因审查与返工出现净减速 → [11 社区脉搏](11-community-pulse.md#4-生产力证据来源范围见各行) / [22 评估](22-agent-evaluation.md) |
| **“不读代码”的全自动软件工厂是否可行** | StrongDM 等激进实践主张代码既不由人写也不由人逐行读，全靠多层自动化仿真与验证体把关 | 业界警示“AI 四骑士”（Slop 堆积、架构疏离、工程师排障技能退化、权责失和）；线上故障时无人理解核心状态机导致 MTTR 飙升 | **验证体系的完备度必须绝对领先于放权程度**；边缘胶水与一次性工具可黑盒按行为接收，核心状态机、安全边界与数据契约必须有人类维护者真正吃透 → [13 §4](13-frontier-radar.md) / [09](09-review-and-quality.md) |
| **代码产出增长是否等于组织提速，以及 `git blame` 作者归属是否仍有效** | 企业纵向案例（[arXiv:2607.01904](https://arxiv.org/abs/2607.01904)，802 人/196K PR）在无 token 上限下 10 个月后实现合并 PR 近翻倍，且表面回滚率未飙升 | Faros AI（10,000+ 人）显示合并 PR +98% 伴随评审耗时 +91%、公司级 DORA 持平；DORA 2024 录得交付稳定性 -7.2%；[arXiv:2607.01904](https://arxiv.org/abs/2607.01904) 同期披露收益集中于新仓且人类评审大幅让位于自动化；[arXiv:2606.20882v1](https://arxiv.org/abs/2606.20882) 论证 AI 生成令 `git blame` / 巴士系数整类失效 | 淘汰采纳率/LoC/裸 PR 数等虚荣指标，改用 14 天返工率、回滚率、超大变更集中度与作者归属失效预警，可离线只读运行 [`audit_git_delivery_telemetry.py`](../experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py)，并用接管小变更核验理解度；**组织级因果归因仍标「未验证」** → [18 §6.1](18-team-adoption.md#61-反虚荣指标仪表盘与作者归属失效防线2026-12-实证补核) |

**依据**：[METR 2026-02 Uplift Update](https://metr.org/blog/2026-02-24-uplift-update/)、Anthropic [10-16 岗位影响观察研究](https://www.anthropic.com/research/employment-at-anthropic)、[Farrag arXiv:2605.01160](https://arxiv.org/pdf/2605.01160)、[He et al. arXiv:2607.01904](https://arxiv.org/abs/2607.01904)、[Wheeler arXiv:2606.20882v1](https://arxiv.org/abs/2606.20882) 与[效能-可靠性悖论核查记录](research/2026-12-12-ai-productivity-paradox-and-git-telemetry-audit.md)；核实 2026-12-12。

## 来源

- Claude Code [官方更新日志（至 `v2.1.340`，2026-12-08）](https://code.claude.com/docs/en/changelog)、[官方文档](https://code.claude.com/docs)与 [Cloud Scheduled Tasks / Routines 说明](https://claude.com/resources/articles/introducing-routines-in-claude-code)
- Anthropic Engineering：[Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode)、[How we contain Claude](https://www.anthropic.com/engineering/how-we-contain-claude)、[Building a C compiler](https://www.anthropic.com/research/building-c-compiler)、[Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps)
- OpenAI：[Harness Engineering](https://openai.com/index/harness-engineering/)、[Codex GitHub Releases（至 `rust-v0.175.0`）](https://github.com/openai/codex/releases)、[SpaceX 收购 Cursor 后供模决定（2026-12-02）](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)
- 开放标准与生态：[MCP `2026-07-28` 规范公告](https://blog.modelcontextprotocol.io/posts/2026-07-28/)、[Agent Client Protocol (ACP) v1](https://agentclientprotocol.com/protocol/v1/session-setup)、[agentskills.io](https://agentskills.io)、[agents.md](https://agents.md)
- 生产复盘与经济学：[Code with Claude 2026（InfoQ）](https://www.infoq.com/news/2026/05/code-with-claude/)、[Cloudflare 推理优化](https://blog.cloudflare.com/obsessive-inference-optimization/)、[GitHub Agentic Workflows GA](https://www.infoq.com/news/2026/11/github-agentic-workflows-ga/)、[Shopify Shop 迁移](https://shopify.engineering/shop-app-migration)、[社区与研究汇总（11）](11-community-pulse.md)
