# AI 生成代码 CWE 漏洞密度与 Diff 级离线安全门禁核查记录

> 核查日期：2026-12-12 · 范围：通用 AI Coding（Veracode Fall 2026 GenAI 代码安全报告、arXiv:2510.26103 大规模 GitHub CodeQL 扫描、语法通过≠安全可合入准则与零依赖 Diff 级 CWE 门禁）

## 1. 结论先行

1. **语法与功能单测 100% 通过，不代表代码安全可合入**：Veracode Fall 2026 GenAI Code Security Report（2026-10-29）对 18 款前沿模型在 4 种语言、4 类高频 CWE 上的 80 项任务实测显示，语法正确率已逼近 **100%**，但平均安全通过率仅从 **56%** 升至 **62%**（仍有约 **38%** 任务产出已知漏洞）；并列榜首的 Claude Opus 5.5 与 GPT-6-Sol 最高也仅 **73%**，垫底模型仍在 **44%–50%**。
2. **模型选型与验证组合的反直觉发现**：
   - **进步集中在“低垂果实”**：6 个百分点的整体跃升主要来自跨站脚本（CWE-80，均值由 15% 升至 18%），而弱加密（CWE-327：87% → 87.4%）、SQL 注入（CWE-89：83% → 83.7%）与日志注入（CWE-117）几乎原地踏步。
   - **通用模型安全性反超代码专精模型**：Veracode 数据显示通用模型安全均分（**54%**）高于代码专精模型（**51%**，差距较 7 月扩大至 3 个百分点），且**中档模型（60%）+ 自动安全扫描**在准确率与成本上优于**最贵前沿模型（73%）裸跑**。
3. **语言非对称性与基准 vs 野生仓库口径差异**：
   - 在 Veracode 合成 4-CWE 基准中（2026-11-12 专题拆解），各语言安全通过率为 **Python 64.22%**、**C# 59.55%**、**JavaScript 56.99%**、**Java 31.00%**（Java 近七成不通过）。
   - 在真实公开 GitHub 仓库的 CodeQL 扫描中（**arXiv:2510.26103v1**，Schreiber & Tippe，7,703 份 AI 归因文件 / 7,117 份可分析文件，检出 **4,241 例、77 类 CWE**），虽然 87.9% 文件未检出 CodeQL 映射 CWE，但动态无类型语言的真实缺陷密度显著高于强类型语言：**Python 16.18%–18.50%** > **JavaScript 8.66%–8.99%** > **TypeScript 2.50%–7.14%**。
4. **工程落地原则**：不要等待模型“自然学会写安全代码”，也不要用高延迟的全仓 SAST 阻塞每次小改动——在提交/PR 入口落地 **仅针对 `unified diff` 新增行的轻量 AST + 结构化 CWE 门禁**，把最常见的 6 类注入与弱加密漏洞拦截在进入人工评审之前，避免落入 Veracode 警示的“Security Token Furnace（反复生成→安全打回→修补重测烧掉 ROI）”。

---

## 2. 一手事实与证据汇总

### 2.1 Veracode Fall 2026 GenAI Code Security Report（2026-10-29 / 11-12 / 12-01）

| 维度 | 核实数据 | 工程启示 | 一手来源 |
| :--- | :--- | :--- | :--- |
| **总体安全通过率** | 18 款模型平均由 **56% → 62%**（漏洞率 **~44% → ~38%**），同期语法正确率近 **100%** | 约每 10 次未加安全约束的 AI 生成任务仍有 ~4 次引入已知漏洞；单测绿灯不可替代安全门禁 | [Veracode Fall 2026 博客（2026-10-29）](https://www.veracode.com/blog/fall-2026-genai-code-security/)、[Business Wire 新闻稿](https://www.morningstar.com/news/business-wire/20261029954519/veracode-finds-first-meaningful-gain-in-ai-code-security-since-2025-as-average-pass-rate-hits-62) |
| **榜首与底部区间** | Claude Opus 5.5 与 GPT-6-Sol 并列 **73%**（较 7 月 GPT-5.5 的 68% 提升）；底部仍为 **44%–50%** | 仅升级最贵模型仍有 27% 失败率；中档模型（60%）配自动扫描比前沿模型裸跑更划算 | 同上 |
| **分 CWE 进展分化** | CWE-80（XSS）贡献绝大部分增幅（均值 15% → 18%）；CWE-327（87% → 87.4%）、CWE-89（83% → 83.7%）、CWE-117 几乎持平 | 需要上下文与数据流意识的注入类缺陷不会随模型规模自动消失 | 同上 |
| **通用 vs 专精模型** | 通用模型均分 **54%** vs 代码专精模型 **51%**（较 7 月 1pt 差距扩至 3pt） | 写得快/通过语法快 ≠ 写得安全，不能凭 Coding 榜单分数豁免安全检查 | 同上 |
| **语言分化（基准）** | **Python 64.22%**、**C# 59.55%**、**JavaScript 56.99%**、**Java 31.00%** | Java 生态模板/框架安全陷阱密度最高，团队须针对语言差异配置强制门禁 | [Veracode Java Problem（2026-11-12）](https://www.veracode.com/blog/ai-code-security-java-problem/) |
| **返工成本与供应链** | “Security Token Furnace” 反复打回侵蚀 AI 提速 ROI；此外 **66%** 最危险长寿漏洞来自第三方依赖（平均修复耗时 **358 天**） | 须同时把关自写代码 Diff 门禁与第三方依赖锁定（参见本仓 Slopsquatting 门禁） | [Veracode Security Token Furnace（2026-12-01）](https://www.veracode.com/blog/ai-coding-roi-security-token-furnace/) |

### 2.2 arXiv:2510.26103v1：公开 GitHub AI 归因代码 CodeQL 实测（2025-10-30）

- **样本与方法**：Maximilian Schreiber & Pascal Tippe（FernUniversität in Hagen）采集了 **7,703** 份明确标注由 AI 工具生成的公开 GitHub 文件（ChatGPT 91.52%、GitHub Copilot 7.50%、Amazon CodeWhisperer 0.52%、Tabnine 0.46%），过滤 586 份非注释误匹配后对 **7,117** 份 Python/JS/TS 文件运行 CodeQL 静态分析（[arXiv:2510.26103](https://arxiv.org/abs/2510.26103) / [HTML 全文](https://arxiv.org/html/2510.26103v1)）。
- **核心发现**：
  - 共检出 **4,241** 例 CWE 实例，横跨 **77** 类 CWE；虽然 **87.9%** 文件未含 CodeQL 可识别的 CWE，但剩余 ~12.1% 集中暴露出显著的语言非对称性：
    - **Python**：**16.18% – 18.50%**（跨工具持续最高）
    - **JavaScript**：**8.66% – 8.99%**
    - **TypeScript**：**2.50% – 7.14%**（静态类型显著压低部分缺陷密度）
  - **工具差异**：没有单一工具在所有语言上全面领先（GitHub Copilot 在 Python 1,739 LOC/CWE 与 TypeScript 上安全密度更优，ChatGPT 在 JavaScript 上表现更好）。

---

## 3. 本仓交付的 Diff 级零依赖离线 CWE 门禁

路径：`experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py`（纯 Python 3 标准库，`README.md` 见同目录）。

- **设计原则**：
  - **Diff 新增行作用域（`scan-diff` / `--git-diff`）**：仅对 `unified diff` 中新引入的 `+` 行告警，避免被历史遗留代码刷屏导致团队关掉门禁；同时提供 `scan-files` 用于定向文件/目录审计。
  - **Python 真 AST + JS/TS 结构化规则**：对 Python 文件优先走 `ast.parse` 检查真实函数调用节点（天然避免文档字符串、注释或测试夹具字符串引发的误报），对 JS/TS 仅扫描非注释代码行。
- **覆盖的 6 类高频 AI CWE**：
  1. `CWE-89`（SQL 注入）：`execute`/`executemany`/`raw`/`query` 等调用中直接拼接 f-string、`%`、`.format()`、`+` 或 JS 模板字符串（放行参数化占位符与纯常量 SQL）。
  2. `CWE-78`（OS 命令注入）：Python `subprocess.*(..., shell=True)` 动态参数、`os.system`/`os.popen` 动态命令，JS/TS `child_process.exec`/`execSync` 动态拼接（放行 `shell=False` 列表参数与静态常量）。
  3. `CWE-327`（弱加密 / 弱哈希）：Python `hashlib.md5`/`sha1`（未显式声明 `usedforsecurity=False`）、`DES`/`ARC4`/`Blowfish`/`MODE_ECB`，JS/TS `crypto.createHash('md5'|'sha1')`、`createCipher('des'|'rc4'|'aes-128-ecb')`（放行 `sha256`/`sha512` 与非安全用途标注）。
  4. `CWE-80`（不安全 XSS Sink）：JS/TS 动态赋值 `innerHTML`/`outerHTML`、`document.write(...)`、`dangerouslySetInnerHTML`，Python `Markup(f"...")`/`mark_safe(...)` 动态插值（放行静态字面量及 `DOMPurify.sanitize(...)`）。
  5. `CWE-117`（日志注入）：Python `logging.*`/`logger.*` 与 JS/TS `console.log`/`logger.*` 直接插值外部请求/用户输入字段（如 `request.*`/`req.query`/`req.body`/`req.headers`/`user_input`）且未剥离换行符。
  6. `CWE-502`（不安全反序列化 / 动态求值）：Python `pickle.loads`/`load`、`marshal.loads`、`yaml.load(...)` 缺 `SafeLoader`/`CSafeLoader`、`eval`/`exec` 动态输入，JS/TS `unserialize(...)`、`eval`/`new Function` 动态输入（放行 `yaml.safe_load`、`json.loads`）。

---

## 4. 误报 / 漏报边界与「未验证」项

| 类别 | 状态 | 说明 |
| :--- | :--- | :--- |
| 6 类高频 AI CWE 的 Python AST / JS/TS 结构规则与 Diff 新增行过滤 | **已本地验证** | 由 `check_ai_cwe_diff_gate.py --selftest`（常规与 `python -O`，14 项无 `assert` 自测）及合成 + 本仓只读 CLI 演示验证 |
| 漏报边界（跨函数污点追踪 / 业务鉴权逻辑 / 商业 SAST/DAST） | **未验证** | 零依赖单文件 AST 门禁不做跨文件/跨函数数据流污点传播，也无法替代完整商业 SAST（CodeQL/Veracode/Semgrep Pro）与动态 DAST |
| 误报边界（自定义封装的 sanitize 函数或非用户可控变量名） | **已知局限** | 若团队使用自定义清洗包装器或内部变量命名恰好匹配 `user_input`/`req.body`，需在审查时人工确认或扩展规则白名单 |
| 独立盲评模型打分 | **未验证** | 本机独立盲评后端配额耗尽，不虚报评分 |
