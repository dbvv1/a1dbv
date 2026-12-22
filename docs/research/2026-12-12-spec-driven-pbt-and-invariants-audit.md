# 2026-12-12 核查：Spec-Driven PBT、不变量先审与防测试继承代码假设

> **结论先行**：让 Agent 读完刚写的代码再去「补单元测试」，最大的结构性缺陷不是覆盖率低，而是**测试继承了代码本身的假设**——把实现细节复述成断言，导致测试全绿却漏掉规格级语义缺陷（状态机残留、账本守恒破缺、权限边界反号、幂等重放）。2026-11 一手实证表明：**先隔离源码、仅凭规格提取语义不变量再生成属性测试（Spec-Driven PBT）**，可在减少 2.4× 测试数量的同时，把单条测试的缺陷产出率提高 2.7×；但它并非替代代码驱动测试——两者在真实应用上有近 60% 缺陷互不重叠，必须按「语义不变量（Spec-Driven）+ 输入鲁棒性（Code-Driven）」双轨互补，并用**主动故障/变异注入**检验不变量门禁本身是否有效。

---

## 一、一手证据核查（2026-10 至 2026-12）

### 1. Spec-Driven PBT：先隔绝源码写不变量，再结合代码找反例

Shukla 等人在 *Spec-Driven PBT: Deriving Semantic Invariants from Code Specifications for Agentic Property-based Testing*（`arXiv:2611.15920v1`，2026-11-11）中提出两阶段信息边界：
- **Step 1（严禁读源码）**：Agent 只能读取 PRD/规格文档，将业务语义不变量写入 `invariants.md`，显式禁止访问 `/inputs/source`，防止先入为主地把实现当真值；
- **Step 2（受控读代码 + Hypothesis 验证）**：在不把实现当作真值的前提下读取代码，定位可证伪输入与边界条件，将不变量转译为可执行的 Hypothesis / `pytest` 属性测试并归类真实缺陷。

在 **ViBench 25 个全栈应用（15 个 ViBench 1.0 + 10 个 ViBench 1.5，由 Claude Opus 4.6 / 5 构建，使用 Claude Opus 5 + Claude Code 评测，盲审并人工抽验 25 个分层缺陷全为真缺陷，Cohen's $\kappa = 0.879$ 粗粒度 / $0.784$ 细粒度）** 上：

| 指标 | Spec-Driven PBT | Code-Driven PBT | 关键结论 |
| :--- | :---: | :---: | :--- |
| 生成属性测试总数 | **566** | 1,384 | 少写 **2.4×** 测试 |
| 含真实缺陷的测试占比 | **34%** | 13% | 有效信号密度明显更高 |
| 发现候选缺陷数 | 126（56 独家） | 113（43 独家） | 总数差异不宣称显著（sign test $p=0.12$） |
| 缺陷产出率（bugs / test） | **0.22** | 0.08 | **2.7×** 效率，在 **25/25** 应用一致成立（$p \approx 6 \times 10^{-8}$） |
| 中位 pytest 执行耗时 | **51 s** | 78 s | 套件快约 35% |
| 单 PRD / 单缺陷成本 | \$8.22 / \$1.63 | \$7.69 / \$1.70 | 总成本接近，单位缺陷略低 |

更关键的是**低重叠与缺陷类型分化**（Table 6）：
- 169 个去重真实缺陷中，两者共同发现 70 个，Spec-Driven 独家 56 个，Code-Driven 独家 43 个（**Jaccard 仅 41%**，即**近 60% 缺陷只被其中一种方法捕获**）。
- **Spec-Driven 独家缺陷 60.7%** 集中于**状态/生命周期/数据完整性（33.9%，19/56）**与**领域逻辑/计算（26.8%，15/56）**（对比 Code-Driven 独家仅 30.2%）；
- **Code-Driven 独家缺陷 48.8%（21/43）** 集中于**输入处理与鲁棒性**（对比 Spec-Driven 独家仅 16.1%，9/56）。
- 在 **PBTBench**（100 题 / 40 个 Python 库 / 365 个注入缺陷）上，Spec-Driven 以 2,314 条测试达到 **88%** 召回（321 缺陷，33 独家），Code-Driven 以 3,135 条测试达到 **85%** 召回（309 缺陷，21 独家），Jaccard 升至 84%（因为 API 文档本身更贴近代码接口）。
- **Appendix F 消融实验**对比纯 Spec-only（78 缺陷，41 独家）与纯 Code-only（117 缺陷，80 独家），Jaccard 仅 23.4%——这直接证明**完全不看代码的纯规格测试同样会漏掉大量实现路径**，最优实践是「先隔绝源码定不变量，再参考代码补触发路径，但永不以代码为真值」。

**论文中的典型分水岭案例**：
- **仅 Spec-Driven 捕获**：§6.2.1 Instagram 关注公开账户时因历史上存在私密账户残留请求导致状态卡死在 `pending`；§6.2.2 GitHub `make_commit` 缺少 `with_for_update()` 行锁导致并发下已接受提交被静默覆盖。
- **仅 Code-Driven 捕获**：§6.3.1 购物车 `qty` 直接裸调 `int()` 在畸形输入下返回 HTTP 500；§6.3.2 Django 用户名 NFKC 规范化不一致。
- **两者都发现但只有规格知道谁对**：§6.4.1 Discord `can_be_kicked` 使用 `rank < myRank` 而踢人接口使用 `rank <= myRank`——没有 PRD 锚定时，代码驱动修复甚至有风险把正确的接口「改错」去迁就错误的前端判断。

**依据**：Shukla et al., *Spec-Driven PBT* (`arXiv:2611.15920v1`, 2026-11-11, https://arxiv.org/html/2611.15920v1)；核实 2026-12-12。

### 2. Certora 2026-11 实战：先审可执行规格，再防「模型作弊」与噪声洪峰

Certora（2026-11-16）结合以太坊基金会（EF）在 Devcon India（2026-11-03）披露的数据指出，AI 降本生成代码与报告后，**人工审查与验真才是真正瓶颈**：
- EF 漏洞收件箱从原本每周约 **5 份**暴增至 2026 年 1 月每日约 **150 份**，其中 **99.95%** 是没有真实漏洞的 AI 噪声；直到强制要求提交**可执行复现证明**（如 Kurtosis 环境 + PoC，由分诊 Agent 自动跑通），误报率才被压至 **1% 以下**。
- 在 ERC-4626 USDC 金库演示中，Agent 先在写代码前起草英文业务属性（人工约 1 分钟即可拍板业务边界，例如「提现永远成功」还是「管理员暂停时禁止提现」），再转译为形式化规则 `othersCannotDiluteShareValue`，最终在 \$100M 规模金库上抓出高水位线向下取整导致的 5 USDC-wei 份额稀释漏洞。
- Certora 特别点出两类高发失效模式：
  1. **把代码翻译成规格**（`x = 5` → 规格写「x 等于 5」），安全增益为零；
  2. **同源盲区 / 模型偷懒**：同一模型同时写规格与代码时会共享假设（*"the agent cheats whenever it can"*）。因此必须用**主动故障/变异注入（mutation injection）**把已知 bug 注入实现，验证不变量门禁是否真的变红，并对关键模块让独立工程师或独立上下文核对规则。

**依据**：Certora, *Reviewing AI-Generated Code: Start With the Spec* (2026-11-16, https://www.certora.com/blog/reviewing-ai-generated-code-start-spec)；核实 2026-12-12。

### 3. 反例与适用边界：警惕「Spec-Driven Delivery」营销膨胀与 Markdown 审查疲劳

并非所有挂着 "Spec-Driven" 名号的流程都有效，2026 年底已出现明确反例：
- **概念泛化风险**：Wasowski（2026-11-17）指出「Spec-Driven Delivery」并非行业公认标准（Gartner、Forrester、Thoughtworks Technology Radar 均未收录），6 家厂商各自给出冲突定义。区分真规格工程与换皮 Prompt 模板的唯一试金石是：**规格是否沉淀为可执行的不变量测试或校验器**，而不是仅供阅读的文档。
- **过度工程与审查疲劳**：codecentric AG（2026-10-22）在为期 3 个月的绿地项目 BMad 试验中发现，AI 生成的 Markdown 规格频繁夹带看似无害的 *"should be configurable"*、*"should be extensible"*，在文档审查时难以察觉，落地后却演变为严重过度工程；Birgitta Böckeler（引自 Codalio 2026-12-07）也警示冗长 Markdown 规格会造成审查疲劳与规格腐烂（*"I'd rather review code than all these markdown files"*）。

**依据**：Wasowski (2026-11-17, https://levelup.gitconnected.com/spec-driven-development-vs-spec-driven-delivery-real-distinction-or-marketing-da7b8e44e70b)、codecentric AG (2026-10-22, https://www.codecentric.de/en/knowledge-hub/blog/code-is-the-best-spec-reviews-in-spec-driven-development)、Codalio (2026-12-07, https://codalio.com/blog/spec-driven-development-in-the-age/)；核实 2026-12-12。

---

## 二、本地离线可复验实验（`experiments/spec-driven-pbt-gate/`）

为把上述结论落地为不依赖外部 API 的可复验门禁，本仓库在 `experiments/spec-driven-pbt-gate/check_spec_pbt_gate.py` 实现了纯 Python 3 标准库的**信用额度/配额状态机（Credit Ledger）离线对比与最小反例收缩门禁**：

1. **4 类语义变异体 vs Code-Driven 单测全绿（假绿）**：
   - `mutant_stale_hold_after_plan_switch`（类比 ViBench §6.2.1）：切换套餐/限额时清空活跃预占表却未退还 `held` 余额；
   - `mutant_partial_capture_leak`（守恒破缺）：部分扣款后忘记把未用完的预占差额退回 `available`；
   - `mutant_limit_off_by_one`（类比 ViBench §6.4.1）：单笔限额误写为 `<` 而非规格要求的 `<=`；
   - `mutant_idempotency_replay`（幂等破缺）：重复 `tx_id` 充值未去重导致双倍入账。
   - **实测结果**：照着实现快乐路径编写的 Code-Driven 单元测试在 4 个语义变异体上**全部通过（4/4 假绿）**；而仅凭规格不变量驱动的种子状态机 PBT 在 `seed=20261212` 下**4/4 全部捕获**，并通过内置 delta-debugging 收缩器把随机操作序列压缩到 **2–3 步最小反例**，同时在干净实现上 100% 通过。
2. **第 5 类畸形输入变异体（验证互补性边界）**：
   - `mutant_malformed_input_crash`（类比 ViBench §6.3.1）：对所有合法整数域输入完全正确，但收到 `None` 或 `"12abc"` 时抛出未捕获 `TypeError` 而非结构化领域错误。
   - **实测结果**：仅生成合法领域操作的 Spec-Driven PBT **漏检**该缺陷，而 Code-Driven 输入鲁棒性测试**立即捕获**——在本地离线环境复现了 `arXiv:2611.15920v1` 的核心互补结论。

---

## 三、工程落地清单与适用边界

### 什么时候必须上 Spec-Driven 不变量 + 变异校验
- 涉及**状态机流转、资金/配额守恒、权限边界（`<` vs `<=`）、并发锁或幂等重放**的核心模块；
- 需求文档/PRD 与现有代码可能存在分歧，需要明确以规格而非当前实现为真值的重构或补测试任务；
- 关键模块提交 PR 前，先用 1–2 分钟人工复核 3–5 条可执行不变量（非长篇 Markdown），再用 1 个刻意注入的故障确认不变量测试真的会变红。

### 什么时候不要硬套
- 一次性脚本、纯文案/静态布局改动，或规格本身缺失/已长期失真且无人维护的遗留模块（此时先补接口契约与回归测试，不要让 AI 编造长篇规格）。

---

## 四、未验证结论（显式边界）

- **未验证**：**在线 LLM 自动从真实 PRD 生成 Hypothesis 属性测试的端到端质量，以及在真实生产代码库（非 ViBench/PBTBench 基准与本地合成状态机）上的误报率、修复耗时与长期维护成本**。本轮仅完成一手论文/实战复盘与本地离线合成状态机门禁验证，尚未在真实多仓库生产代码上运行在线 LLM 生成对比实测。
