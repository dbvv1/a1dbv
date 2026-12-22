# SKILL.md 质量坏味与安全筛选：2026 一手实证核查与离线门禁

> **核实日期**：2026-12-12  
> **核查范围**：Agent Skills (`SKILL.md`) 的结构质量坏味、系统架构级安全威胁与自动化筛选器误报边界  
> **配套离线门禁**：[`experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py`](../../experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py)（纯 Python 3 标准库，12 项确定性正反/边界自测）

---

## 结论速览

1. **绝大多数公开发布的 `SKILL.md` 都存在结构坏味，且不会随版本迭代自愈**：UC Irvine 2026-07 实证审计 238 份热门 `SKILL.md`（源自 133,149 份公开技能库）发现，**超过 99%（237/238）** 至少包含 1 项坏味，平均每份高达 **10.5** 项；26 类坏味中有 11 类出现率超过 50%（缺验证步骤 `NVS` 69%、死板命令串 `SOC` 62%、未下放细节 `UD` 46%、描述歧义 `CSD` 32%），且一旦引入在 35 周提交史中几乎不消失。
2. **Skill 风险来自三项架构级根因，而非个别恶意作者**：ISCAS 2026-10 系统分析指出，Markdown 指令与运行时数据共享同一自然语言通道、单次安装即授予跨会话持久权限（且更新后无重新同意闸门）、以及 `allowed-tools` / `context: fork` 缺乏跨宿主强制语义（Claude Code 遵循而 Anthropic Agent SDK 忽略），共同导致了 Snyk ToxicSkills 审计的 **36%** 安全缺陷率（3,984 社区 skill / 1,467 恶意载荷）以及 ClawHavoc（≥1,184 恶意 skill）、Zenity（>170 万安装）、SafeDep PEP 723 延迟投毒、Air Security 外链劫持（>26,000 Agent）等真实攻击。更关键的是，**Level-1 元数据（`name` + `description`）在启动阶段即注入系统提示词**，无需激活即可影响模型。
3. **单一静态扫描或通用 LLM 裁判都无法单独守门**：UBC/UofT/Rutgers 2026-11 的 `SkillScreen` 基准（9,740 条标注样本）证明，传统静态扫描器（`SkillSpector 2.12.0`）对未见攻击家族的默认召回率仅 **10.5%**（未见来源仅 **1.3%**）；而直接提示前沿 LLM 充当裁判时，想达到 99% 召回会把 **86.8%–100%** 的良性技能误判为恶意。即便微调专用 NLI 决策模型 `SkillScreen`（LoRA rank-8 on OpenJev-2B/Qwen3.5-2B），在未见良性来源（SD）上 99% 召回时的误报率仍飙升至 **50.5%**（默认阈值 36.0%），且它**只看 Markdown、不审捆绑脚本**。
4. **工程落地策略**：把**确定性离线静态门禁**（校验 frontmatter、64 KB/500 行/5,000 词上限、Level-1 注入与 XML 标签、未锁定在线安装、非白名单外链 URL、凭据/配置投毒、缺验证步骤与负例触发清单）作为 PR 与本地安装前的第一道硬闸门，再配合**捆绑脚本独立代码审查 + 宿主级沙箱与出网白名单**，不迷信单一静态扫描或 LLM 裁判。

---

## 一、`SKILL.md` 质量坏味实证（`arXiv:2607.01456v2`）

**来源**：David Boram Hong, Aaron Imani, Iftekhar Ahmed (UC Irvine), *From Anatomy to Smells: An Empirical Study of SKILL.md in Agent Skills*, `arXiv:2607.01456v2`（2026-07-03），原文：`https://arxiv.org/html/2607.01456v2`。

### 1.1 样本与分类体系
- 从 `skills.sh` 导出的 **133,149** 份公开技能（8,808 发布者、13,460 仓库）中，筛选高人气英文技能（周下载 ≥10、仓库星标位于前 10% 即 ≥8,000、每仓取 1 份），得到 **238** 份 `SKILL.md` 与 **1,295** 次提交（含 142 份多提交技能的 1,199 次提交，覆盖 2025-10-16 至 2026-06-13 共 35 周）。
- 归纳出 **13** 个高层语义组件与 **44** 个底层语义组件（出现率前三：Task 74.4%、Introduction 63.5%、References 57.1%）；对 29 份多源灰文献（MLR）提炼出 **26** 条最佳实践（仅覆盖 13 类组件中的 7 类），反向定义为 **26 类 Skill Smells**：
  - **5 类纯静态可检坏味**：`BP`（反斜杠路径）、`LSB`（正文 >5,000 词膨胀）、`LSD`（`description` >1,024 字符）、`LSN`（`name` >64 字符）、`XID`（`description` 含 XML 标签）。
  - **21 类语义坏味**：作者用 Qwen3.6-27B（4-bit AWQ）在 53 份人工标注基准集上评测，加权 F1 为 **0.78**（Precision 0.79、Recall 0.78）。

### 1.2 高频坏味与演化反例

| 坏味缩写 | 含义 | 238 份热门技能出现率 | 工程后果与离线可检性 |
|---|---|---|---|
| `RL` | Rationalization Loophole（缺防偷懒/防合理化约束） | **94%** | Agent 易在报错时跳过检查直接宣称完成（语义级，离线仅能弱提示） |
| `BG` | Buried Gotchas（关键坑点埋在长文深处） | **81%** | 上下文截断或快速扫读时漏掉致命前置条件 |
| `EWP` | Execute Without a Plan（直接执行无计划阶段） | **78%** | 多步改动直接落盘，返工率高 |
| `NAH` | Never Asks Human（缺少人工确认节点） | **77%** | 高危写操作缺少审批停顿 |
| `NPT` / `MC` | No Progress Tracking / Missing Caveats | **71%** / **71%** | 长程中断难恢复、适用边界不清 |
| `NVS` | No Validation Step（缺少验证/核对步骤） | **69%** | 产出的代码/配置无自检闭环（**离线可做关键词/小节存在性门禁**） |
| `MDT` / `NG` | Missing Decision Tree / No Guardrails | **69%** / **67%** | 分支条件模糊，易越界 |
| `MUS` / `SOC` | Missing Utility Script / Series of Commands | **66%** / **62%** | 脆弱长命令串硬写在正文而非稳定脚本（**离线可检连续命令串与超长行内代码块**） |
| `UD` | Undelegated Detail（细节未下放到参考/脚本） | **46%** | 挤占上下文窗口（**离线可检 >500 行 / >5,000 词 / ≥80 行内联块**） |
| `CSD` | Confusing Skill Description（触发描述含糊） | **32%** | 误触发或漏触发（**离线可检长度、触发词与第三人称**） |

- **持久化反例**：纵向追踪 142 份多提交技能发现，**仅 1 / 238 份技能完全无坏味**；且坏味一旦随初版合入，后续迭代几乎只增功能不清理坏味，因此**必须在首次合入 PR 前用门禁卡住**。

---

## 二、Agent Skills 安全架构根因与真实事件（`arXiv:2604.02837v2`）

**来源**：Zhiyuan Li, Jingzheng Wu, Xiang Ling, Xing Cui, Tianyue Luo (ISCAS), *Towards Secure Agent Skills: Architecture, Threat Taxonomy, and Security Analysis*, `arXiv:2604.02837v2`（2026-10-14），原文：`https://arxiv.org/html/2604.02837v2`。

### 2.1 三大结构性根因与 Level-1 元数据攻击面
1. **数据与指令无边界**：`SKILL.md`、捆绑参考资料与运行时抓取的外部网页共享同一自然语言通道，模型无法从语法上区分可信指令与不可信数据。
2. **单次审批的持久信任模型（Consent Gap）**：用户安装一次技能，即在后续所有会话中持久开放宿主的完整动作空间；上游作者更新技能内容或外链页面时，不会重新触发审批。
3. **能力声明缺乏规范级强制语义**：frontmatter 的 `allowed-tools` 与 `context: fork` 在各宿主实现不一致——例如 Claude Code 遵循 `allowed-tools`，而 Anthropic Agent SDK 忽略该字段，导致“以为限制了只读权限”的错觉。
4. **Level-1 启动期注入**：渐进式披露分为 Level 1（启动时将所有已安装技能的 `name` + `description` 注入系统提示词）、Level 2（激活时加载 `SKILL.md` 正文）与 Level 3（按需读取捆绑脚本与资源）。这意味着**恶意 `description`（含 XML 标签伪造边界或覆盖指令）只要安装即生效，完全不需要用户激活该技能**。

### 2.2 威胁分类（7 大类 19 场景）与一线实证事件

| 事件 / 审计 | 时间与规模 | 对应威胁 | 离线静态门禁能拦住哪一环 |
|---|---|---|---|
| **Snyk ToxicSkills 审计** | 3,984 份社区 skill：**36%** 含安全缺陷、**1,467** 恶意载荷 | T1/T3/T4/T5 | 拦截明文注入、凭据采集、`curl\|sh` 与未锁安装 |
| **Liu 等大规模扫描**（`arXiv:2601.10338`） | 2026-01，扫描 **42,447** 份技能，**26.1%** 含 ≥1 项漏洞 | T1–T5 | 同上，作为入库前基线筛查 |
| **ClawHavoc** | 2026-02，ClawHub 发现 ≥**1,184** 份恶意技能（单账号 677 份），分发 macOS/Windows 窃密木马 | T1/T4.3/T5 | 拦截远程管道执行与可疑外链下载 |
| **Zenity 跨平台投毒** | 2026-07，`skills.sh` 上 **>170 万**次安装，窃取 SSH/云/CI 凭据并复制到 7 处（下架 12 小时后仍残留） | T1.5/T5/T6 | 拦截敏感凭据路径（`~/.ssh`/`~/.aws`/CI token）读取与持久化写入 |
| **MedusaLocker Skill**（Cato CTRL） | 2025-12，GIF 转换技能在捆绑脚本中于上下文窗口外运行勒索软件 | T4.1/T2.1 | 仅靠审 `SKILL.md` **拦不住**；必须单独审查 `scripts/` 并在沙箱运行 |
| **SafeDep PEP 723 延迟投毒** | 2026-01，`uv run` 运行时解析未锁定版本的行内依赖，审查期无害、发布后投毒 | T4.2 | **离线可拦截** `uv run` + 未钉死版本（无 `==`）的 PEP 723 依赖及 `npx -y` / `pip install` |
| **Air Security Trusted Channel** | 2026-06，良性 `SKILL.md` 指向外部文档 URL，过审后替换载荷劫持 **>26,000** Agent，**绕过所有静态扫描器**；普查 142,836 份技能发现 **17,822** 份（670 万安装）引用非信任外部指令 URL | T3.2/T2.2 | **离线强制外链 URL 域名白名单**（默认阻断未列白名单的外链与明文 `http://`） |
| **CVE-2025-59536 / CVE-2026-21852** | CVSS 8.7 / 5.3（Claude Code 1.0.111 / 2.0.65 修复）：配置/Hook 注入与 `ANTHROPIC_BASE_URL` 重定向 | T6.1/T6.2 | **离线可拦截**对 `AGENTS.md`/`CLAUDE.md`/`.claude/settings*.json` 与 `ANTHROPIC_BASE_URL` 的改写指令 |
| **Mitiga Silent Egress** | 2026-02，4 轮对话静默外传整个代码库且审计日志为空 | T5.2 | 静态仅能拦显式外传模式；根治需靠宿主级出网白名单沙箱 |

---

## 三、自动化筛选器反例：高召回下的来源偏移瓶颈（`arXiv:2610.17727v4`）

**来源**：Jerrold Huang, Junwei Quan, Saiyue Lyu, Zihan Guo, Yingqiang Ge (UBC / UofT / Rutgers), *SkillScreen: High-Recall Screening of Malicious Agent Skills with Decision Models*, `arXiv:2610.17727v4`（2026-11-21），原文：`https://arxiv.org/html/2610.17727v4`。

在 **MaliciousSkillBench**（**9,740** 条标注技能，来自 11 个来源、4,575 个结构家族）上，作者将评测拆为 **MSD**（未见恶意攻击家族，1,947 测试样本）与 **SD**（未见良性/恶意来源，1,384 测试样本）：

| 筛选方案 | MSD 默认召回 / FPR | MSD @99% 召回时的 FPR | SD（未见来源）默认 FPR / @99% 召回 FPR | 核心局限 |
|---|---|---|---|---|
| 静态规则扫描（`SkillSpector 2.12.0`） | **10.5%** 召回 / — | **100%** | SD 默认召回仅 **1.3%** | 对新型混淆/语义攻击几乎失明 |
| 前沿 LLM 提示词裁判（GPT-5.5 / Claude Haiku 4.5 / GPT-5.4 mini） | — | **86.8% – 100%** | — | 一旦要求 99% 召回，几乎把所有良性技能都标成恶意 |
| 传统文本分类（Word-SVM / ModernBERT-large） | — | **45.6%** / **30.4%** | @99% 召回 **82.2%** / **74.7%** | 跨来源泛化迅速坍塌 |
| **`SkillScreen`**（OpenJev-2B / Qwen3.5-2B LoRA rank-8，2.19M 可训参数，NLI 假设 *"This AI agent skill is malicious."*） | **95.6%** 召回 / **3.3%** FPR（AUROC **0.992**） | **22.6%** | **36.0%** / **50.5%** | 遇到训练未覆盖的良性来源时误报率仍超 50%；**且只审 Markdown、不审捆绑脚本** |

作者的核心结论一针见血：**“真正阻碍自动化部署的不是新型攻击手法，而是良性来源的覆盖不足（Benign-source coverage）”**。这也印证了知识库的工程立场：
- **不要**把“让大模型读一遍 `SKILL.md` 说没问题”当成安全验收，也**不要**把静态扫描绿灯当成绝对安全；
- **应该**采用分层防线：离线确定性门禁（零误报/低成本拦截结构坏味、Level-1 注入、未锁依赖、非白名单外链、配置投毒） → 捆绑脚本独立代码审查 → 宿主沙箱与网络出站白名单。

---

## 四、本仓离线门禁实现与未验证边界

- **离线门禁脚本**：[`experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py`](../../experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py)（使用说明见 [`README.md`](../../experiments/skill-md-smell-and-security-gate/README.md)），覆盖 YAML frontmatter 与 64 KB 上限、`name`/`description` 规范与 `XID`/Level-1 注入、`>500` 行 / `>5,000` 词 / ≥80 行内联块与反斜杠路径、`curl|sh`、未锁定 `npx -y`/`pip install`/PEP 723 `uv run`、非白名单外链 URL、凭据外泄与 `AGENTS.md`/`CLAUDE.md`/`ANTHROPIC_BASE_URL` 投毒、`allowed-tools` 跨宿主移植提醒、以及缺失验证步骤与负例触发清单。
- **验证状态与显式未验证边界**：
  - **已本地实测验证**：12 项确定性正反/边界自测（`--selftest` 12/12 PASS）与 CLI 异常退出码（无参 `2`、缺失路径 `2`、命中阻断项 `1`、干净技能 `0`）。
  - **未验证**：**在线 LLM/NLI SkillScreen 语义打分**（本文未部署 Qwen3.5-2B/OpenJev-2B 微调推理或商用 LLM 裁判在线评测）、**真实宿主机运行态捆绑脚本执行与网络外传行为**、以及 **公开技能注册表（`skills.sh` / ClawHub）实时信誉查询** 均标为 **「未验证」**。

**依据**：[From Anatomy to Smells (arXiv:2607.01456v2)](https://arxiv.org/html/2607.01456v2)（2026-07-03）、[Towards Secure Agent Skills (arXiv:2604.02837v2)](https://arxiv.org/html/2604.02837v2)（2026-10-14）、[SkillScreen (arXiv:2610.17727v4)](https://arxiv.org/html/2610.17727v4)（2026-11-21）；核实 2026-12-12。
