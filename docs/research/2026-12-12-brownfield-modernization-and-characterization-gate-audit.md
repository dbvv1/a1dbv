# 遗留代码库（Brownfield）AI 改写非对称失效与表征测试前置门禁调研（2026-12-12）

> 目的：核查 2026 年遗留代码库（Brownfield）AI 现代化与重构的一手实证与工程实践，厘清「何时可直接交给编码 Agent、何时必须先补爆炸半径核验与表征测试、何时需要人工架构签收」的决策门槛，并交付零依赖离线静态+表征测试门禁 `experiments/brownfield-characterization-gate/`。

## 1. 一手实证与核心发现

### 1.1 复杂度与成本的显著非对称（arXiv:2608.28972v1，2026-08-29）

- **来源**：Iago da Silva Rodrigues Alves, Cristiano Politowski, João Eduardo Montandon, *Legacy System Modernization with Coding Agents: A Case Study*（[arXiv:2608.28972](https://arxiv.org/abs/2608.28972) / [HTML 全文](https://arxiv.org/html/2608.28972v1)，2026-08-29）。
- **实验场景**：真实企业级 ERP（Visual Basic 6，生产运行逾 20 年，服务逾 200 家客户；示例 `MEASUREMENTS` 模块服务 219 家客户、约 299K LOC，业务逻辑与 `.frm` 窗体及 `.cls` 领域类高度耦合），使用 **Claude Code 2.1.96 + Opus 4.6 1M** 以单次生成策略迁移至 **C# .NET 10**（保留原数据库），覆盖 **12 个功能点**（低复杂度 6 个：11–15 条指令；中复杂度 4 个：27–39 条指令；高复杂度 2 个：58–72 条指令）。
- **核心量化结果**（按业务规则/校验与数据库持久化状态是否等价评判）：
  - **整体平均等价率**：**70%**。
  - **低复杂度功能**：**92%** 等价率，平均消耗 **1.47M tokens**（**$1.66**）。
  - **中复杂度功能**：**81%** 等价率。
  - **高复杂度功能**：**47%** 等价率，平均消耗 **9.09M tokens**（**$10.28**，约为低复杂度的 **6 倍成本**，而等价率腰斩）。
- **失败机理与作者自述边界**：
  - 论文 §5.1–§5.2 指出，Agent 擅长显式规则（Explicit Rules），但在碎片化代码与隐式业务规则（Implicit Rules）上极易失效；
  - 论文明确标注结论效度边界：高复杂度样本仅 2 个功能点、仅覆盖 VB6→C# 单一语言对与单一 Agent/模型组合，因此该比例应视为「复杂度引发非对称衰减」的方向性实证，不可机械套用为所有语言或代码库的精确预测值。

### 1.2 隐式契约缺失与「语法正确但语义漂移」静默破坏

- **Tian Pan（2026-04-19）**：*AI Coding Agents on Legacy Codebases: What Works and What Backfires*（[原文](https://tianpan.co/blog/2026/04/19/ai-coding-agents-brownfield-legacy-code)）指出，在缺乏文档化隐式契约的遗留单体中，一旦超出严格任务边界，编码 Agent 往往不会以编译报错或崩溃方式显式失败，而是产出**看起来合理、语法完全正确、却语义错误（plausible-looking, syntactically valid, semantically wrong）的静默回归**并滑过代码评审进入生产；对隔离模块编写覆盖正常路径、边界与既有行为的**表征测试（Characterization Tests）**是置信度最高的切入点，遗留仓的 AI 生产力只有在先完成表征测试、经校验的文档与显式化隐式契约后才会复利增长。
  - *核查注记*：本仓核查中未在检索到的原文片段中核实到具体的「40% 线上排障」百分比，因此不在正文或指南中将该百分比作为原文定论引用。
- **Addy Osmani（2026-09-14）**：*Brownfield Agentic Engineering*（[原文](https://addyo.substack.com/p/brownfield-agentic-engineering)）提出核心铁律：**「Lock today's behavior before you let anything improve it」**——先从零风险任务起步（解释模块行为 + 生成表征测试），连同遗留系统里的「丑陋行为（ugly parts）」一并锁定，因为业务可能正依赖这些历史怪癖，而 Agent 极易在全绿的 happy-path 测试下「好心修掉」它们。

### 1.3 两阶段迁移与领域专家规则校验

- **Cyber Management Alliance（2026-11-20）**：*How AI Is Changing Legacy Code Modernization in 2026*（[原文](https://www.cm-alliance.com/cybersecurity-blog/how-ai-is-changing-legacy-code-modernization-in-2026)）报告一家区域银行在两周内用 AI 为 1,100 个 COBOL 程序生成文档，经两位资深 COBOL 工程师复核约 **85%** 可直接使用、其余需小幅修正（说明 AI 生成的遗留文档必须作为领域专家的初稿而非权威真相）；同时警示既不能机械逐行翻译（"JOBOL"），也绝不能在单次跃迁中同时「翻译 + 重构架构」，而应采用**两步法**：第一步先保真翻译并由等价测试锁死行为，第二步待等价性通过后再做架构清理。
- **DesignVerse（2026-11-03）**：*AI Legacy Software Modernization: Rules Before Rewrites*（[原文](https://designverse.ai/blog/brownfield-legacy-software-modernization)）同样强调在 AI 改写前先抽取业务规则并由具名领域专家签收，禁止将未经人工确认的 AI 推断规则直接当成需求规格。

## 2. 遗留代码库 AI 改写决策门槛（收敛结论）

结合上述实证，改写遗留模块前应先做**静态爆炸半径分级**与**表征测试前置门禁**：

| 爆炸半径分级 | 触发条件（Python 离线门禁默认阈值） | 是否可直接交给 Agent 改写 | 强制前置门禁 |
|---|---|---|---|
| **AUTO（低风险）** | 扇入调用方 `<= 1` **且** 单函数最高分支复杂度 `< 8` **且** 隐式副作用类别 `== 0` | 可直接小步改写 | 跑通既有单测与 lint/类型检查 |
| **REVIEW（中风险）** | 扇入调用方 `2–4` **或** 最高分支复杂度 `8–14` **或** 存在 `1–2` 类隐式副作用（如文件/DB I/O、非确定性时间/随机、全局状态、宽泛异常吞没） | 不可直接盲改；须先补表征测试 | 先做模块行为文档化 + 生成覆盖正常/边界/异常/历史怪癖的 Golden-Master 表征测试并锁定当前行为，再按两步法小步改写与逐项 diff 评审 |
| **HUMAN_GATE（高风险）** | 扇入调用方 `>= 5` **或** 最高分支复杂度 `>= 15` **或** 隐式副作用类别 `>= 3` **或** 含动态执行（`eval`/`exec`/`subprocess`）**或**（扇入 `>= 3` 且副作用 `>= 2`） | **禁止**单次端到端 AI 重写 | 必须先由熟悉业务的工程师完成规则签收与架构拆分边界（Strangler Fig / 分片），锁定全路径 Golden-Master 表征测试与持久化状态快照后再逐片受控迁移 |

## 3. 本仓交付的离线门禁实现

位于 `experiments/brownfield-characterization-gate/`（零第三方依赖，纯 Python 3 标准库）：

1. **静态爆炸半径分析器（`blast-radius`）**：基于 `ast` 扫描目标 Python 模块，统计仓内扇入调用方数量、单函数/模块圈复杂度与 7 类隐式副作用标记（全局状态、环境变量修改、文件/数据库 I/O、网络 I/O、非确定性时间/随机、动态执行、宽泛异常吞没），输出 `AUTO` / `REVIEW` / `HUMAN_GATE` 分级与强制前置条件。
2. **确定性黄金主表征测试对比器（`demo-synthetic` / 可复用 API）**：对旧实现与 AI 改写候选同时回放正常、边界、异常与历史怪癖用例，严格比对返回值（含类型与 `Decimal` 精度）、异常类型以及入参原地修改快照，精准拦截「语法编译全绿、happy-path 全过、但悄悄改坏四舍五入/负数退款/异常契约/入参副作用」的静默语义漂移。

## 4. 适用边界与「未验证」项

- **未验证 — 跨语言企业级 ERP 在线迁移实跑**：本仓离线门禁仅在 Python AST 静态分析与合成遗留计费/解析模块上完成端到端确定性自测；未在真实 VB6→C# 或 COBOL→Java 企业级 ERP 代码库及生产数据库上做在线迁移复跑。
- **未验证 — 独立第三方盲评（Blind-Eval）**：当前本地宿主机盲评后端配额受限，本轮未产出独立模型盲评分，仅由本地脚本实测（常规与 `python -O` 自测、合成与真实仓只读 CLI 演示、`check_repo.py`、`check_public.py`）提供机械验证。
- **静态扇入分析边界**：Python 动态导入（`importlib.import_module`）、反射调用或跨语言 RPC 调用无法由纯 AST 导入扫描完全捕获，高风险系统仍须辅以运行期追踪（OTel/APM）或调用图工具核验。
