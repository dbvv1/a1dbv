# LLM-as-a-Judge 代码评审「迎合偏差与位置偏差」核查与离线校准（2026-12-12）

> 归属主题：通用 AI Coding（自动代码评审与 Agent 评测）  
> 对应文档：[22 Agent 评估](../22-agent-evaluation.md)、[09 评审与质量](../09-review-and-quality.md)  
> 配套离线校准器：`experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py`

## 1. 一手论文实证汇总

| 论文与发表信息 | 样本规模与实验设计 | 核心实证数据与结论 |
|---|---|---|
| [Beyond Consensus: Mitigating the Agreeableness Bias in LLM Judge Evaluations](https://arxiv.org/abs/2510.11822)（Suryaansh Jain, Umair Z. Ahmed, Shubham Sahai, Ben Leong；arXiv:2510.11822v2，2025-12-24 修订，ICLR 2026 投稿） | **366 份 Python 程序**代码反馈评审任务，对比 **14 款前沿 LLM** 作为验证器。 | LLM 评审员存在严重**迎合/正向偏差（Agreeableness Bias）**：对合格输出的真阳率 **`TPR > 96%`**，但对缺陷输出的真阴率 **`TNR < 25%`**。在正负样本不平衡下，单评审员与**多数投票（Majority Voting）**都会系统性高估质量且仍放过大量缺陷；作者提出对缺失投票鲁棒的**少数票否决（Minority-Veto）**策略，并结合少量人工真值做回归偏差校准，将最大绝对误差压至 **`1.2%`**（较 14 款前沿 LLM 最优集成提升 **2×**）。 |
| [Judging the Judges: A Systematic Study of Position Bias in LLM-as-a-Judge](https://aclanthology.org/2025.ijcnlp-long.18/)（Lin Shi 等；arXiv:2406.07791，IJCNLP-AACL 2025） | **15 款 LLM 评审员** × MTBench 与 DevBench 22 项任务 × ~40 候选模型，共 **>150,000 次评测实例**。 | 提出三维位置偏差框架：**重复稳定性（Repetition Stability）**、**位置一致性（Position Consistency，A/B 与 B/A 互换）**与**偏好公平性（Preference Fairness）**。实证位置偏差并非随机噪声，随评审员与任务剧烈变化；它对 Prompt 长度不敏感，但**强烈受候选方案质量差距影响**（两方案越接近，顺序互换翻转率越高）。 |
| [Bias in the Loop: Auditing LLM-as-a-Judge for Software Engineering](https://arxiv.org/abs/2604.16790)（Zixiao Zhao, Amirreza Esmaeili, Fatemeh Fard；arXiv:2604.16790，2026-04-18） | 覆盖**代码生成、代码修复与测试生成**三类软件工程任务，通过受控单因素提示干预测量逐点评审敏感度。 | 即使**底层代码完全未变**，细微提示线索与语义等价扰动也能系统性改变 LLM 评审判决，甚至翻转任务级结论与相对模型排名。作者建议软件工程 Judge 评测必须与准确率并列报告**偏差敏感度**并强制显式控制。 |

## 2. 工程落地门槛：何时可用、何时必校准

1. **严禁单看总准确率（Accuracy）接收 LLM 评审员**：当 PR 合格率本身较高（如 2:1 或 4:1）时，一个只说“通过”的迎合型评审员也能拿到 70%–80% 总准确率，却在缺陷拦截上几乎失明（`TNR < 25%`）。上线前必须在**预埋已知缺陷的金标集**上分算 `TPR` 与 `TNR`，将 `TNR` 设为硬底线（建议门禁基线 `TNR >= 60%`，高风险模块更高）。
2. **多评审员合并不要默认多数投票**：当多个 LLM 共享迎合偏差时，3 个评审员里往往只有 1 个能抓到某类隐蔽缺陷，多数投票会把它投掉。缺陷阻断场景应优先评估**少数票否决（Minority-Veto，如 `k=1` 或大面板 `k=2`）**，并显式记录它带来的 `FNR`（合格代码被误拒复核）代价。
3. **成对 A/B 比较必须强制顺序互换**：对同一对候选补丁分别跑 `A/B` 与 `B/A`；若翻转率超过阈值（如 `flip_rate > 15%` / `position_consistency < 85%`），直接判该评审员配置不可信，不得用于模型或方案选型。
4. **宏观通过率必须做偏差校准**：需要向团队汇报“自动评审通过率”时，先在少量人工真值上标定 `(TPR, FPR)`，再用 Rogan-Gladen / 回归校准扣除假阳膨胀，避免把虚高通过率误判为研发质量提升。

## 3. 离线校准器实测结果

`experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py`（纯 Python 3 标准库，14 项无 `assert` 自测，兼容 `python -O`）内置合成校准演示：

- **逐项迎合偏差演示（30 条预埋样本：20 合格 + 10 缺陷，3 评审员，含缺失投票）**：
  - 单评审员 `judge_alpha` 总准确率高达 **73.33%**（`TPR = 95.00%`），但缺陷拦截率 **`TNR = 30.00%`**，被校准器直接拦截；
  - **多数投票**下 `TNR` 反而塌缩至 **`10.00%`**（原始通过率虚高至 `96.67%` vs 真实 `66.67%`）；
  - **少数票否决（`k=1`）**将 `TNR` 提升至 **`70.00%`**（`+60.00%`），代价为 `FNR` 由 `0.00%` 升至 `10.00%`，且经 Rogan-Gladen 校准后的通过率精确回归 **`66.67%`**。
- **成对顺序互换演示（20 组 A/B vs B/A 互换，10 组小差距 + 10 组大差距）**：
  - 含首因偏差的评审员总体翻转率 **`35.00%`**（小差距组 **`60.00%`** vs 大差距组 `10.00%`），被门禁拦截（退出码 `2`）；
  - 校准后的稳定评审员位置一致性 **`95.00%`**（翻转率 `5.00%`），通过门禁（退出码 `0`）。

## 4. 适用边界与「未验证」声明

- **已验证（本地离线）**：预埋缺陷金标 `TPR/TNR` 校准、少数票否决 `TNR/FNR` 权衡、缺失投票鲁棒性、Rogan-Gladen 通过率校准与 A/B 顺序互换翻转率审计（常规与 `python -O` 14/14 自测全过）。
- **未验证**：
  1. 在线多模型 API 盲评实跑的真实费用、延迟与跨厂商相关性；
  2. 大型工业多语言 PR 集上少数票否决引入的人工复核工时增幅；
  3. 独立多模型盲评（当前本地盲评后端额度受限，本轮未产出盲评分数）。
