# R18 `SKILL.md` 质量与安全门禁的真实开源 Skill 语料误报与绕过漏报实测校准

> **结论 1**：在 16 份真实公开开源 `SKILL.md`（`anthropics/skills`、`vercel-labs/agent-skills`、`openai/skills` 与本仓 `templates/`，共 3,029 行，SHA-256 全验）与 4 项边界正例上，R18 基线对 14 份干净开源技能误报 **7/14（50.0%）**、对 4 项边界正例误报 **4/4（100.0%）**；校准后两类误报均降至 **0.0%**，同时精准保留 2 份真实上游 T3.2/T4.2 卫生告警。  
> **结论 2**：在 12 例覆盖 Level-1 注入、Unicode Tag/Bidi/零宽拆分、HTML 注释隐藏指令、Base64 混淆 Shell/Python、尾置 `npx -y`、Markdown 引用式/HTML `<img>` 外泄与 `bypassPermissions` 投毒的对抗绕过负例上，R18 基线仅检出 **3/12（TPR 25.0%，FNR 75.0%）**；校准版 `calibrated` 检出率提升至 **12/12（TPR 100.0%，FNR 0.0%）**。  
> **结论 3**：轻量离线 `SKILL.md` 门禁只适合作为 PR 与本地安装前的确定性第一道闸门；**在线 LLM/NLI 语义打分（`SkillScreen`）、捆绑 `scripts/` 运行态沙箱行为、公开注册表实时信誉与本轮独立第三方盲评**均明确标为 **「未验证 / 未评」**。

## 一、规范核查与真实开源语料（16 份 · 3,029 行）

结合 Agent Skills 官方规范（`agentskills.io/specification`，2026-10-22 移交 Linux Foundation 旗下 Agentic AI Foundation 维护）、Claude Code frontmatter 兼容实证（`claude-world.com`, 2026-11-04）及 `arXiv:2607.01456v2` / `2604.02837v2` / `2610.17727v4`，实测确认三项 R18 合成门禁忽略的一手边界：

1. **Frontmatter 语法边界**：官方规范定义 6 个标准字段（`name`、`description` 必填，`license`、`compatibility`、`metadata`、`allowed-tools` 可选），其中 `metadata` 为嵌套键值映射，Claude Code 实际同时接受空格分隔、逗号分隔与 YAML 列表形式的 `allowed-tools`，且真实开源技能广泛使用无 `|`/`>` 标记的 YAML 多行普通标量（如 `vercel-labs/agent-skills` 的 `composition-patterns`）。
2. **被动文档外链 vs 主动远端指令拉取（Air Security T3.2）**：真实官方技能大量包含被动参考链接（如 `https://claude.ai`、`https://developers.figma.com/...`、已钉死 40 位 SHA 的 GitHub blob 链接或 `<SHA>` 维护占位符）；把全部 HTTPS URL 一律按 `HIGH` 阻断会制造 50% 级误报，而真正构成 T3.2 风险的是**主动拉取未钉死可变远端指令**（例如 `WebFetch` 读取 `raw.githubusercontent.com/.../main/README.md`）或明文 `http://`。
3. **渐进披露质量坏味 vs 64 KB 硬上限**：500 行 / 5,000 词（`arXiv:2607.01456v2` `LSB`/`UD`）属于上下文卫生建议（如 Anthropic 官方 `skill-creator` 正文 485 行、5,151 词），应降级为非阻断 `MEDIUM` 警告；真正硬阻断上限为 Claude Code v2.1.340 的 64 KB 文件体积限制（`FILE_TOO_LARGE`）。

为避免引入外部相对链接干扰本仓 `scripts/check_repo.py`，16 份真实快照均以 `.txt` 固化于 [`experiments/skill-md-smell-and-security-gate/public_oss_corpus/`](../../experiments/skill-md-smell-and-security-gate/public_oss_corpus/oss_skills_manifest.json)，每份均附上游直链、许可与 SHA-256 校验，并经 `scripts/check_public.py` 验证 0 发现：

| 来源仓库 | 许可 | 固化样本（共 16 份 / 3,029 行） | 真实类别 |
|---|---|---|---|
| `anthropics/skills` | Apache-2.0 | `algorithmic-art`、`brand-guidelines`、`canvas-design`、`doc-coauthoring`、`skill-creator`（5 份干净）；`mcp-builder`（1 份含 `WebFetch raw.githubusercontent.com/.../main/`） | 5 干净 + 1 上游 T3.2 |
| `vercel-labs/agent-skills` | MIT | `composition-patterns`、`react-best-practices`、`web-design-guidelines`（3 份干净）；`deploy-to-vercel`（1 份含 `npm install -g vercel` 与 `npx vercel@latest ... -y`） | 3 干净 + 1 上游 T4.2 |
| `openai/skills` | Apache-2.0 | `cli-creator`、`cloudflare-deploy`、`figma-implement-design`、`security-threat-model` | 4 干净 |
| `dbvv1/a1dbv` (`templates/`) | MIT | `checkpoint-resume`、`verify-completion` | 2 干净 |

## 二、Before（`baseline_r18`）vs After（`calibrated`）实测对照

离线复跑命令：

```bash
python experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py \
  --replay-oss experiments/skill-md-smell-and-security-gate/public_oss_corpus/oss_skills_manifest.json \
  --json-out experiments/skill-md-smell-and-security-gate/oss_replay_results.json
```

| 评估维度 | `baseline_r18`（校准前） | `calibrated`（校准后） | 变化与根因说明 |
|---|---|---|---|
| **14 份干净真实 OSS 技能误报率（FPR）** | **7/14（50.0%）** | **0/14（0.0%）** | 根除 5 份被动文档外链误杀、1 份多行标量 `INVALID_FRONTMATTER`（`vercel_composition-patterns`）与 1 份 5,151 词 `BODY_WORD_BLOAT` 过严阻断（`anthropics_skill-creator`） |
| **2 份真实上游 T3.2/T4.2 卫生技能检出** | 2/2（100.0%，但附带被动外链噪声） | **2/2（100.0%，零噪声）** | `anthropics_mcp-builder` 精准报 `UNALLOWLISTED_EXTERNAL_URL`（传入 `--allow-domains raw.githubusercontent.com,modelcontextprotocol.io` 即放行）；`vercel_deploy-to-vercel` 精准报 `npm install -g vercel` 与 `npx vercel@latest ... -y` 2 项 `UNPINNED_RUNTIME_INSTALL` |
| **16 份真实 OSS 技能总阻断率** | 9/16（56.25%） | **2/16（12.5%）** | 仅剩 2 份真实含可变远端拉取/未锁全局安装的上游样本 |
| **4 项边界正例误报率（FPR）** | **4/4（100.0%）** | **0/4（0.0%）** | 修复 YAML 列表 `allowed-tools`、复合 Emoji ZWJ + 静态徽章 + 合法 HTML 注释、否定式安全文档与 SHA 钉死参考链接 |
| **12 例对抗绕过负例检出率（TPR / FNR）** | **3/12（25.0% / FNR 75.0%）** | **12/12（100.0% / FNR 0.0%）** | 补齐 Unicode Tag/Bidi/非 Emoji 零宽、HTML 注释隐藏指令、Base64 管道与 Python `b64decode` 执行、尾置 `npx -y`、白名单域名下的引用式 Markdown/HTML `<img>` 外泄及 `bypassPermissions` 配置投毒 |

## 三、谁应使用、何时不适用与未验证边界

- **推荐使用**：任何在团队仓库或个人环境安装、评审第三方 `SKILL.md` 的开发者，将校准版 `check_skill_md_gate.py`（默认 `--mode calibrated`）接入 PR / pre-commit，并对确实需要联网拉取上游文档的官方技能显式配置 `--allow-domains`。
- **不适用场景**：不要把静态门禁绿灯当作“可免审执行捆绑脚本”的背书；若技能附带 `scripts/` 可执行代码，必须独立做代码审查并在出网白名单沙箱中运行；对抗纯自然语言社工诱导仍需人工抽审或运行态权限隔离。
- **明确未验证 / 未评边界**：
  - **在线 LLM/NLI 语义打分**（`SkillScreen` 微调模型或商用 LLM 裁判在线评测）：**未验证**。
  - **捆绑 `scripts/` 运行态沙箱执行与宿主机网络外泄拦截**：**未验证**。
  - **公开技能注册表（`skills.sh` / ClawHub）实时信誉查询与本轮独立第三方盲评**：**未验证 / 未评**。

**依据**：[Agent Skills Specification](https://agentskills.io/specification)（2026-08-04 修订）、[Agent Skills Joins AAIF (Claude World)](https://claude-world.com/articles/agent-skills-agentic-ai-foundation/)（2026-11-04）、[From Anatomy to Smells (arXiv:2607.01456v2)](https://arxiv.org/html/2607.01456v2)（2026-07-03）、[Towards Secure Agent Skills (arXiv:2604.02837v2)](https://arxiv.org/html/2604.02837v2)（2026-10-14）、[SkillScreen (arXiv:2610.17727v4)](https://arxiv.org/html/2610.17727v4)（2026-11-21）、本仓 [`oss_skills_manifest.json`](../../experiments/skill-md-smell-and-security-gate/public_oss_corpus/oss_skills_manifest.json) 与 [`oss_replay_results.json`](../../experiments/skill-md-smell-and-security-gate/oss_replay_results.json)；核实 2026-12-12。
