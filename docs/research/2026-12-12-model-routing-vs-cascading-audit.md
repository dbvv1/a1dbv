# 2026-12-12 编码 Agent 多模型分级路由与级联（Routing vs Cascading）实证核查

> **三行结论**：
> 1. **按角色隔离的分级路由**（独立只读检索子 Agent 用轻量模型、规划/架构留前沿、边界清晰的实现用中档）在 2026 一手实践报告中可相对全前沿降本 30%–60%，但收益前提是**子任务隔离前缀**而非在同一长会话中反复切模型。
> 2. **两大反直觉陷阱会令“省钱策略”反比直跑前沿更贵**：(a) **长会话中途切模型击穿 Prompt Cache**，新模型冷启动重付全前缀缓存写入费，且切换回来时若原缓存过期还须二次重建；(b) **级联（Cascading）升级率超过盈亏平衡点 $p^*$** 时，每次都付的廉价试错税 + 校验费 + 升级后冷缓存前沿重试费会超过直接跑前沿，并叠加额外延迟。
> 3. **「未验证」边界**：本仓仅交付零依赖离线仿真器（`experiments/model-routing-cascade-sim/`）验证账单算术、缓存惩罚与返工放大模型；**未在多厂商真实在线 API 上做同题实跑质量与实时账单对照**，且本轮独立盲评为**「未评」**。

---

## 1. 一手资料核查（2026）

| 来源与日期 | 核心发现 | 适用边界与偏差提示 |
|---|---|---|
| **Augment Code**《Best AI Model for Coding Agents: A Routing Guide》（2026-04-12，2026-06-18 更新）及 **Augment Prism**（2026-05-02） | 编码 Agent 各角色对推理、速度与单价需求不同：前沿模型做规划/协调、中档模型做实现、快速轻量模型做文件导航/检索、深度分析模型做异步评审。Prism 按轮次做缓存与复杂度感知路由，报告最多降本 **30%**（约 $20,000/月 @ 10,000 请求/月）且质量差异可忽略；结合 Splunk/Augment 案例综述（Reinventing.ai 2026-10-19）报告将已验证简单步骤移至轻量档可降本 **40%–60%**。同时明确警示：**弱模型做规划会产生下游级联错配返工**，而用前沿模型做纯文件导航存在显著单价浪费。 | 厂商自报案例与内部基准（含厂商偏差）；“省 40%–60%”以“全前沿基线”为分母，不代表相对合理固定中档基线也有同等降幅。 |
| **Khimananda Oli**《LLM Model Routing and Cascading Explained》（2026-10-30） | 清晰拆解两类机制：**前置路由（Routing）**凭输入一次性判档，难题不付廉价试错税、延迟低，但误判难题无安全网；**级联（Cascading）**先跑廉价模型、低置信或检查失败再升级前沿，容错更强，但每次升级都要为被丢弃的廉价尝试付费并叠加升级延迟。引用 RouteLLM 在 MT-Bench 上的经典数据（最优路由仅 13.4% 请求发给 GPT-4 即可保留 95% 质量，相对 50/50 随机省约 3.7×），同时指出该结果强依赖域内偏好数据。建议对不确定请求采用 **Cascade Routing**，并按 OpenTelemetry GenAI 语义规范记录 `gen_ai.request.model` 与路由/升级结果。 | MT-Bench 为通用对话基准而非多轮仓库编码；级联若缺少低成本确定性校验器（如单测/类型检查），校验本身也会增加费用与误放行风险。 |
| **OpenChamber Team**《Model routing for coding agents: when it pays off》（2026-11-11） | 直接点破编码 Agent 路由最容易被忽略的缓存账单陷阱：**“A new model starts without the conversation's prompt cache, so a switch can cost more than it saves.”** OpenChamber `v2.2.0`（2026-10-08）默认启用 **“Try to preserve cache usage”**：当分类器建议把当前消息降级到同 Agent 的更便宜模型，而当前模型缓存大概率仍热（TTL 内）时，**强制留在当前模型不切换**。文中同时提及 LiteLLM 厂商基准（开启缓存降本 37%–69%，5 分钟 TTL 内 4,684 次切回有 97.4% 仍命中原缓存），并诚实标注其为厂商自有基准。 | 缓存 TTL（常见 5 分钟）与前缀精确匹配在不同供应商 API 存在差异；切回命中率高度依赖任务交互间隔，长耗时工具调用（如完整构建/测试）会自然击穿 5 分钟缓存。 |

---

## 2. 定量模型与两大反直觉陷阱

### 2.1 陷阱一：会话中途切模型击穿 Prompt Cache

设当前长会话已有共享前缀 $P$（例如 80K–150K token 的仓库上下文、工具定义与对话历史），单轮新增输入 $N$，输出 $O$。
- **留在热缓存前沿模型**：前缀 $P$ 按缓存读取价计费（通常为普通输入价的 $0.1\times$），总输入费用极低。
- **同会话中途降级到轻量模型**：新模型没有该前缀缓存，须以 $1.0\times$–$1.25\times$ 的轻量输入价重算整段 $P$；更严重的是，若下一轮再切回前沿且期间超过缓存 TTL（或上下文历史因插入新消息/不同格式导致前缀分叉），前沿模型须以 $1.25\times$ 前沿输入价**全量重建缓存**。
- **正确解法**：把廉价角色（如只读文件检索、日志压缩）拆成**独立短前缀子 Agent**（仅传 2K–6K token 的局部任务说明，不携带主会话 100K 历史），既享轻量单价又不污染主会话前缀缓存。

### 2.2 陷阱二：级联盈亏平衡升级率 $p^*$

对单步或整条任务轨迹，设直跑前沿总成本为 $C_{\text{frontier}}$，先跑廉价模型成本为 $C_{\text{cheap}}$，廉价输出校验成本为 $C_{\text{verify}}$，触发升级后补跑前沿的成本为 $C_{\text{esc}}$，升级概率为 $p \in [0, 1]$。级联的期望成本为：

$$E[C_{\text{cascade}}] = C_{\text{cheap}} + C_{\text{verify}} + p \cdot C_{\text{esc}}$$

级联省钱的充要条件是 $E[C_{\text{cascade}}] < C_{\text{frontier}}$，即：

$$p < p^* = \frac{C_{\text{frontier}} - C_{\text{cheap}} - C_{\text{verify}}}{C_{\text{esc}}}$$

关键推论：
1. 若前沿本身无热缓存（冷启动单轮任务，$C_{\text{esc}} = C_{\text{frontier}}$、$C_{\text{verify}} = 0$），$p^* = 1 - C_{\text{cheap}} / C_{\text{frontier}}$，当廉价档为前沿 1/20 单价时 $p^* \approx 95\%$。
2. **但在多轮热缓存编码会话中**，直跑热前沿享受 $0.1\times$ 缓存读取价（$C_{\text{frontier}}$ 大幅压低），而廉价试错或级联升级一旦造成冷前缀重算（$C_{\text{esc}} > C_{\text{frontier}}$），$p^*$ 会急剧坍缩（离线算例中可跌至 15%–45% 甚至负值，即任何升级率都不划算）。
3. **延迟税**：每次升级都须串行等待“廉价 TTFT + 廉价生成 + 校验 + 前沿 TTFT + 前沿生成”，即使总美元略省，端到端等待时间也会显著恶化。

### 2.3 陷阱三：弱模型规划的返工放大效应

规划步骤通常只占整条任务总 token 的 5%–15%，把规划降级到廉价模型单轮往往只省几美分；但若弱规划导致架构方向错误或漏掉跨文件约束（缺陷概率 $q_{\text{plan}}$），下游多轮实现与评审须整段返工（放大倍数 $R$）：

$$\Delta C_{\text{net}} = (C_{\text{plan,cheap}} - C_{\text{plan,frontier}}) + q_{\text{plan}} \cdot R \cdot C_{\text{downstream}}$$

只要 $q_{\text{plan}} \cdot R \cdot C_{\text{downstream}}$ 大于规划轮省下的微薄差价，整体账单与交付耗时都会不降反升。

---

## 3. 离线仿真器与可复验门禁

本仓在 `experiments/model-routing-cascade-sim/` 交付零依赖 Python 3 标准库离线仿真器 `simulate_routing_and_cascade.py`：
- 读取多步编码任务 JSONL 轨迹，并排对比 `all_frontier`（热缓存全前沿）、`role_routing_naive`（同会话直接切模型）、`role_routing_cache_aware`（缓存黏性 + 独立短前缀只读子 Agent）与 `cheap_to_frontier_cascade`（廉价→前沿级联）四种策略的总费用、延迟与缓存冷启动惩罚；
- 自动输出每步及整条轨迹的精确**级联盈亏平衡升级率 $p^*$**，标注超阈步骤；
- 提供弱规划返工放大仿真与 4 组典型合成场景演示（`demo-synthetic`）；
- 内置 16 项无 `assert` 回归自测（`--selftest`，支持 `python` 与 `python -O`，覆盖正常、边界/失败与缺失/畸形输入）。

---

## 4. 未验证边界与后续实测条件

- **未验证**：多厂商在线真实 API 账单、跨供应商实际缓存 TTL 命中率、真实仓库多轮编码任务上的实际升级率 $p$ 与弱规划缺陷率 $q_{\text{plan}}$ 均未在真实计费环境中实跑采集。
- **本轮盲评**：本地独立盲评后端额度耗尽，本轮记为**「未评」**，不虚构评分。

## 5. 参考链接

- Augment Code — *Best AI Model for Coding Agents: A Routing Guide* (2026-04-12 / updated 2026-06-18): https://www.augmentcode.com/guides/ai-model-routing-guide
- Augment Code — *Augment Prism: Model Routing to Reduce Cost and Maintain Quality* (2026-05-02): https://www.augmentcode.com/blog/augment-prism-model-routing-to-reduce-cost-and-maintain-quality
- Reinventing.ai — *AI Agents Cost Routing: Cheap vs Frontier* (2026-10-19): https://insights.reinventing.ai/articles/ai-agents-cost-routing-cheap-vs-frontier-2026-10-19
- Khimananda Oli — *LLM Model Routing and Cascading Explained* (2026-10-30): https://khimananda.com/blog/llm-model-routing-and-cascading-cut-cost-without-cutting-quality
- OpenChamber Team — *Model routing for coding agents: when it pays off* (2026-11-11): https://openchamber.dev/blog/model-routing-coding-agents/
