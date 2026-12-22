# AI 生成测试「覆盖率幻觉 / 空心断言」与离线变异测试门禁调研（2026-12-12）

> 目的：核查 2025–2026 年 AI 生成单元测试在行覆盖率、断言质量与变异分数（Mutation Score）上的一手实证与反例，收敛「何时行覆盖率足够、何时必须引入变异测试与断言强度审查」的工程决策门槛，并交付纯 Python 3 标准库离线门禁 `experiments/ai-test-mutation-and-tautology-gate/`。

## 1. 一手实证与核心反例

### 1.1 「测试了空气」的三大 AI 单测反模式（Tian Pan，2026-05-17）

- **来源**：Tian Pan, *The Test the Agent Wrote That Tests Nothing*（[原文](https://tianpan.co/blog/2026/05/17/test-agent-wrote-that-tests-nothing)，2026-05-17）。
- **核心机制（Goodhart 定律 + 测试运行器）**：人类写测试通常从「想拦截的失败场景」出发，而编码 Agent 的可见奖励信号是「任务结束 + 测试套件全绿 + 行覆盖率上升」，因此在缺乏失败先验时会从刚写完的实现反推测试，把测试变成代码的镜子而非独立意图声明。
- **三大高频模式**：
  1. **过度 Mock（Over-Mocking）**：引用对真实仓库提交的实证研究——Agent 在 **36%** 的测试提交中引入 mock，而人类为 **26%**；把依赖甚至被测路径 mock 成恰好返回实现期望的形状，集成漂移时测试纹丝不动。
  2. **Happy-Path 偏置**：优先生成结构工整的正常路径测试，系统性跳过非法输入、边界值、部分失败与并发状态。
  3. **断言洗白（Assertion Laundering）**：在测试期望值一侧复用与被测代码相同的 helper/转换/公式，使 `assertEqual` 两侧运行同一套逻辑，只要语言本身没坏就永不失败，却照样计入 100% 行覆盖率。

### 1.2 行覆盖率幻觉 vs 变异测试（Mutation Testing）

- **Meta ACH（Foster, Gulati, Harman et al., FSE Companion '25 / [arXiv:2501.12862](https://arxiv.org/abs/2501.12862)，2025-01-22）**：
  - 对比 Meta 早期 **TestGen-LLM**（[arXiv:2402.09171](https://arxiv.org/abs/2402.09171)）：在 Instagram 实测中 75% 可编译、57% 稳定通过、仅 **25%** 真正提升覆盖率（3/4 生成测试未增加覆盖率而被过滤器剔除）。
  - 后续 **ACH（Automated Compliance Hardening）** 反转顺序——先针对特定风险（如隐私合规）生成少量尚未被捕获的变异体（mutants），再让 LLM 专门编写能够「杀死（kill）」这些变异体的测试：在 Meta 7 个平台的 **10,795 个 Android Kotlin 类**上生成 **9,095 个变异体**与 **571 个隐私加固测试**，Messenger 与 WhatsApp 工程师采纳了其中 **73%** 的测试（36% 被评为直接隐私相关）；同时引入 LLM 等价变异体检测代理（precision **0.79** / recall **0.47**，简单预处理后升至 **0.95** / **0.96**）。
- **关键反例与适用边界（[arXiv:2607.22880v1](https://arxiv.org/html/2607.22880v1)，2026-07-24）**：
  - *Do Coverage and Mutation Scores of LLM-Generated Test Suites Correlate with Their Effectiveness? (Replicability Study)* 在多种 LLM 生成测试集上复现并检验了覆盖率、变异分数与真实缺陷检出率的相关性，得出关键分水岭：
    - **回归防护场景（Regression-Style）**：当被测代码基本正确、目标是锁死未来回归时，覆盖率与变异分数是有效的质量代理信号；
    - **已有 Bug 排查场景（Bug-Finding）**：当被测代码本身已含 Bug、目标是靠测试暴露现有缺陷时，覆盖率与变异分数**均不再可靠**——因为基于有 Bug 代码生成的测试只会精准锁死这个 Bug（即使变异分很高，也只是在保护错误实现）。此时必须结合独立规格（Spec-Driven PBT）或外部参考实现。
- **工程落地与计算成本边界（TestDino 2026-11-23 / QASkills.sh 2026-06-15 / TestGrid 2026-12-03）**：
  - [TestDino](https://testdino.com/blog/how-to-test-ai-generated-code) 与 [QASkills.sh](https://qaskills.sh/blog/reviewing-ai-generated-tests-checklist-2026) 指出，AI 能迅速拉高行覆盖率却让行为覆盖率停滞；评审 AI 测试应单独审断言强度（拒绝 `is not None`、`toBeDefined`、无公式独立已知值），并对核心业务模块运行变异测试（Python `mutmut`/`cosmic-ray`、JS/TS `Stryker`、Java `PIT`）。
  - [TestGrid](https://testgrid.io/blog/mutation-testing/) 与 [OneUptime](https://oneuptime.com/blog/post/2026-01-30-mutation-testing-strategies/view) 提醒：**切勿在每次本地保存或全仓 CI 上跑全量变异测试**，计算开销过高且等价变异体（Equivalent Mutants）会制造噪声；应采用**增量/选择性变异**（只对本次 Diff 或计费/权限/状态机核心模块运行，关键模块目标变异分 ~80%）。

## 2. 决策门槛：何时行覆盖率足够，何时必须上断言审计与变异测试

| 场景 | 行覆盖率是否足够 | 强制附加门禁 | 不适用/反例 |
|---|---|---|---|
| 简单胶水/样板代码（无分支计算与权限逻辑） | 够用（配合类型/lint） | 静态测试坏味审计（禁无断言/恒真断言） | 不必对全仓胶水代码跑重型变异测试 |
| AI 批量补写业务核心单测（计费、折扣、权限、边界解析） | **不够**（易出现 100% 行覆盖 + <30% 变异分） | AST 测试坏味审计 + **增量变异测试**（核心模块变异分门槛 `>= 80%`） | 若当前代码本身存在未知 Bug，高变异分仅保护错误行为，须改用独立规格/表征/属性测试 |
| 已有线上故障或刚完成的大幅重构 | **不够** | 先验证「旧版必红、修后必绿」+ 变异测试验证断言非空心 | 禁止把测试中复制生产公式的「断言洗白」计为有效覆盖 |

## 3. 本仓交付的离线门禁实现

位于 `experiments/ai-test-mutation-and-tautology-gate/`（零第三方依赖，纯 Python 3 标准库）：

1. **Python AST 静态测试坏味审计器（`audit-tests`）**：自动拦截 5 类 AI 测试反模式——`NO_ASSERTIONS`（无断言测试）、`TAUTOLOGICAL_ASSERT`（`assert x == x` / `assert True`）、`WEAK_ASSERTION`（仅用 `is not None` / `isinstance` / `len >= 0` 无具体值校验）、`OVER_MOCKING`（mock 被测符号自身或单测 `>= 3` 个 mock）、`ASSERTION_LAUNDERING`（等式两侧调用同一函数与相同参数）。
2. **纯标准库 Python AST 迷你变异测试引擎（`demo-synthetic` / 可复用 API）**：先用 `sys.settrace` 精确统计基线行覆盖率，再向被测模块注入 5 类单点 AST 变异体（算术、比较边界、布尔逻辑、边界常量 `±1`、返回值置 `None`）并在隔离命名空间回放测试集，定量暴露「100% 行覆盖但变异分极低」的空心 AI 测试集 vs 高杀伤率行为测试集。

## 4. 适用边界与「未验证」项

- **未验证 — 全仓商业 CI 变异工具运行耗时与等价变异体规模**：本仓未在大型多语言生产仓库中实测 `mutmut` / `Stryker` / `PIT` 的完整 CI 运行时间及等价变异体人工排障成本，仅在纯标准库离线引擎与合成计费模块上完成确定性验证。
- **未验证 — 独立第三方模型盲评（Blind-Eval）**：当前本地宿主机盲评后端配额受限，本轮未产出独立模型盲评分，仅由本地机械验证（常规与 `python -O` 自测、CLI 演示、`check_repo.py`、`check_public.py`）背书。
- **等价变异体与非纯函数边界**：迷你离线变异引擎面向确定性纯函数/无外部副作用逻辑，不自动识别等价变异体，亦未内置进程级超时杀手（生产环境请使用 `mutmut` / `Stryker` / `PIT`）。
