# 2026-12-12 核查记录：AI 依赖幻觉（Slopsquatting）供应链风险与离线多生态依赖门禁

**核心结论**：代码生成模型捏造不存在的第三方包名并非偶发噪声，而是可被攻击者系统性收割的供应链攻击面（**Slopsquatting**）。2025–2026 年一手实证表明，商用模型与开源模型的依赖名幻觉率分别达 **≥5.2% 与 21.7%**（近 4 倍差距），且约 **45%** 的幻觉包名会在重复提示中稳定复现；当 Agentic CLI / IDE 自动执行 `pip install` / `npm install` 时，人工审视包名的最后一道缓冲被绕过，单次安装即可触发 `postinstall` 窃密并固化进锁文件。**仅靠字符串拼写相似度（Typosquatting 检测）或「检查包名是否已存在于 PyPI/npm」均会漏网**；可复验的本地防线是「**锁文件与白名单离线核对 + 跨生态混淆检测 + 已知投毒指标拦截 + 禁止未批准自动安装**」，并在联网 CI 侧配合私仓代理与包龄冷却策略。

---

## 一、一手研究与真实供应链事件核查（2025–2026）

### 1. 大规模实证基线（USENIX Security 2025 / `;login:`）

Joseph Spracklen 等人在 USENIX Security 2025 杰出论文（`;login:` 2025-06-17 / 07-03 更新）中评估了 16 款主流商用与开源 LLM，在约 19,000 条提示（两组各约 9,500 条）下生成 **576,000** 份 Python 与 JavaScript 代码样本并对照 PyPI/npm 核验：

| 指标 | 实测数值 | 工程含义 |
| --- | --- | --- |
| 总体平均依赖幻觉率 | **19.6%–19.7%**（440,445 次幻觉引用） | 跨模型、跨语言的系统性现象，非个别模型缺陷 |
| 商用模型 vs 开源模型幻觉率 | **≥5.2% vs 21.7%**（约 4× 差距） | 本地/开源小模型在无依赖约束时更易捏造包名 |
| 唯一捏造包名数量 | **205,474** 个不存在的包名 | 攻击面大但高度可聚类，便于批量抢注 |
| 幻觉包名复现稳定性 | 同提示复现 **~45%**（10 次重跑摘要中约 **43%**）；10 次后续提示至少再现一次 **~60%** | 攻击者无需赌单次巧合，只需抢注高频稳定幻觉名即可持续捕获受害者 |
| 温度与缓解权衡 | 温度 `0.7–1.0` 时开源模型生成的幻觉包甚至超过有效包；自检可识别约 **80%**（ChatGPT/DeepSeek）；微调可降 >80% 但损害代码质量 | 降低采样温度有效但不能归零；模型自检仍有 ~20% 漏检，不能替代确定性门禁 |

**关键反直觉发现（朴素存在性检查失效）**：该研究与后续行业分析均指出，简单让 Agent 或脚本「去 PyPI / npm 查一下这个包存不存在」**无法防御 Slopsquatting**——一旦攻击者抢注了高频幻觉名并配上伪造 README 与 GitHub 仓库，存在性查询反而会给出「合法存在」的假绿信号。

### 2. 2026 年真实投毒与传播事件（区分 Slopsquatting 与凭据失窃）

| 事件 / 包名 | 生态 | 攻击机制 | 核实影响与事实 | 分类 |
| --- | --- | --- | --- | --- |
| `unused-imports`（PhantomRaven 行动） | npm | LLM 将合法包 `eslint-plugin-unused-imports` 幻觉简写为 `unused-imports` | Koi Security 披露的 PhantomRaven 行动共含 **126** 个恶意 npm 包、累计 **>86,000** 次下载；即便在 npm security-hold 后，2026 年 2 月初仍录得约 **233 次/周**下载 | **典型 Slopsquatting** |
| `huggingface-cli`（PoC 验证） | PyPI | 合法 CLI 实为 `huggingface_hub` 子命令，AI 建议安装独立 `huggingface-cli` 包 | 研究员 Bar Lanyado 在公开仓库文档直接复制 AI 建议命令后注册空壳验证，3 个月累计 **>30,000** 次下载 | **典型 Slopsquatting** |
| `react-codeshift` | npm | 拼接式幻觉包名通过 AI 生成的 Agent Skill 模板扩散 | 研究员 Charlie Eriksen 发现该包已扩散至 **237** 个代码仓库，日常下载由自主 Agent 执行自身生成的配置触发 | **Agent Skill 传播型 Slopsquatting** |
| `polymarket-kit` | npm | 冒充型工具包投递 RAT 与凭据窃取载荷 | OX Security（2026-10）记录的 AI 生态仿冒与恶意载荷案例 | **仿冒/恶意供应链包** |
| `litellm` / `telnyx`（TeamPCP 行动，2026-03） | PyPI | 凭据失窃与维护者权限接管（`litellm` 后门 3 小时约 47K 下载） | 属于**既有合法包被接管**，而非模型捏造不存在的包名；二者需区分治理（锁版本哈希 + 延迟升级 vs 禁止未锁定新依赖） | **凭据接管（非 Slopsquatting）** |

**依据**：USENIX Security 2025 (`https://www.usenix.org/conference/usenixsecurity25/presentation/spracklen`) 与 `;login:` 全文 (`https://www.usenix.org/publications/loginonline/we-have-package-you-comprehensive-analysis-package-hallucinations-code`)；Cloud Security Alliance Research Note（2026-04-19，`https://labs.cloudsecurityalliance.org/wp-content/uploads/2026/04/CSA_research_note_slopsquatting-ai-supply-chain_20260419-csa-styled-1.pdf`）；Endor Labs（2026-09-11，`https://www.endorlabs.com/learn/slopsquatting-when-ai-agents-hallucinate-malicious-packages`）；OX Security（2026-10，`https://www.ox.security/academy/code-security/slopsquatting-when-ai-hallucinates-package-names-and-attackers-move-in/`）；核实 2026-12-12。

---

## 二、为什么传统防线挡不住 Slopsquatting？

1. **Typosquatting 检测只抓拼写微差，漏掉语义捏造**：传统拼写距离（如 `lodahs` → `lodash`、`reqeusts` → `requests`）只覆盖人工手误。Endor Labs（2026-09）归纳 LLM 依赖幻觉的三种主要形态——**拼接真实包片段**（如 `react-codeshift`）、**跨生态混淆**（在 Python 中引用 `lodash`/`axios`，或在 JS 中引用 `requests`/`beautifulsoup4`）、**填补细分能力空缺**（如 `quantum-fast-json-parser`）——其中纯语义捏造与任何流行包的编辑距离都很远。
2. **Agentic CLI 自动安装消除人工瞥见**：在 Cursor、Claude Code、Copilot 或 MCP 工具链中，模型不仅写代码，还直接调用终端执行 `pip install` / `npm install` / `npx -y`。一旦安装执行，恶意 `setup.py` / `postinstall` 脚本立即读取环境变量、云凭证与 Git Token，并把恶意包写入 `package-lock.json` / `requirements.lock` 带入 CI/CD。
3. **跨 Agent 技能文件放大传播**：`react-codeshift` 案例表明，单次幻觉写入 `SKILL.md`、脚手架模板或文档后，会被后续 Agent 会话反复照单执行，形成自我放大的自动投毒闭环。

---

## 三、离线多生态依赖门禁实现与复验边界

本仓在 [`experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py`](../../experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py) 落地纯 Python 3 标准库离线多生态依赖门禁（零外部依赖、可离线嵌入 pre-commit 与 PR CI），检查 5 类确定性规则：

1. **`UNLOCKED_NEW_DEPENDENCY`**：清单（`package.json` / `requirements.txt` / `pyproject.toml`）或源码 `import` / `require` 引入了本地锁文件（`package-lock.json` / `pnpm-lock.yaml` / `yarn.lock` / `requirements.lock` / `poetry.lock` / `uv.lock`）与人工审批白名单（`allowlist.json`）均未收录的第三方包（自动排除 Python stdlib、Node 内置模块、相对路径与本仓局部模块）。
2. **`CROSS_ECOSYSTEM_CONFUSION`**：在 Python 清单/源码中出现 npm 流行包名，或在 JS/TS 清单/源码中出现 PyPI 流行包名。
3. **`TYPOSQUAT_SIMILARITY`**：与 Python/npm 常用高危包名编辑距离 `≤ 2`（Levenshtein）的未批准包名。
4. **`KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR`**：命中已披露的 Slopsquatting / PhantomRaven / 仿冒指标（`unused-imports`、`huggingface-cli`、`react-codeshift`、`polymarket-kit` 等），即使已被误锁入 lockfile 也触发 `CRITICAL` 阻断。
5. **`UNAUTHORIZED_AUTO_INSTALL`**：AI 生成的 diff / 脚本包含未锁定、非离线模式的自动安装命令（`pip install`、`uv pip install`、`npm install`、`pnpm add`、`yarn add`、`npx -y`），要求改用 `npm ci --offline` / `pip install --no-index -r requirements.lock` 或经人工审批后显式标注。

### 适用边界与「未验证」项

- **已验证（本地离线确定性）**：对统一 diff、清单文件、Python/JS/TS 源码导入与锁文件/白名单的离线交叉核验，以及 12 组正例/负例/边界自检（详见 `experiments/slopsquatting-dep-gate/results.json`）。
- **未验证（在线注册表实时信誉查询）**：本离线门禁**不联网访问** PyPI / npm 注册表，因此**包发布年龄冷却期（如 7–14 天隔离）、维护者账号变更历史、下载量异常突增、Sigstore / npm Provenance 在线验签**在本仓实验中明确标注为 **「未验证」**。生产环境必须在联网 CI 或企业私仓代理（Artifactory / Verdaccio / Devpi）与在线 SCA（Socket / Endor Labs / OSV-Scanner）中补齐这一层。
