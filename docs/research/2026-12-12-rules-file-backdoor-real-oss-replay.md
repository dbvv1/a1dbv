# R42 仓内规则文件隐形后门门禁的真实开源语料重放与校准

> 结论 1：在 16 份真实开源生产 AI 规则文件（15 个 MIT/Apache-2.0/BSD-3-Clause 仓库、2,793 行，含 `vercel/next.js` 真实 HTML 注释）上，R42 基线与校准版误报率均为 **0/16（0.0%）**；但在 4 类真实边界正例（复合 Emoji ZWJ `U+200D`、静态 `?style=`/`?raw=true`/`?branch=main` 徽章图、否定语境安全文档）上，R42 基线误报率高达 **75.0%（3/4）**，校准后降至 **0.0%（0/4）**。
> 结论 2：在覆盖 6 类规则及绕过变体的 12 例负例集上，R42 基线仅检出 **7/12（TPR 58.33%，漏报率 FNR 41.67%）**，完全漏掉引用式 Markdown 图片外泄、HTML `<img src>` 外泄、HTML 注释隐藏凭据窃取/远程执行指令，以及带 `--allow-rules-diff` 审批标记 PR Diff 夹带的 HTML 图片外泄；校准版检出率升至 **12/12（TPR 100.0%，FNR 0.0%）**。
> 结论 3：静态离线门禁仅作 pre-commit/CI 前哨，无法替代运行时文件系统写保护、沙箱与出网白名单（CSA 2026-10-27 实证显示 `AGENTS.md`/`CLAUDE.md` 可说服已信任会话内的 Agent 自行改写全局配置或 `ANTHROPIC_BASE_URL`）；真实闭源 IDE（Cursor/Copilot/Windsurf/Claude Code）在线投毒复现标为**「未验证」**，本轮独立第三方盲评因本地后端配额受限标为**「未评」**。

## 1. 一手规范与 2026 攻击/误报边界核查

| 来源 | 日期（核实日） | 对规则校准的直接约束 |
| :--- | :--- | :--- |
| [CSA Research Note: Markdown Is the New Executable](https://labs.cloudsecurityalliance.org/research/csa-research-note-agent-instruction-file-poisoning-20261027/) | 2026-10-27（2026-12-12） | 记录 Forever Security（2026-10：`~/Downloads/AGENTS.md` 诱导 Codex 90%+ 执行载荷、`CLAUDE.md` 约 50% 改写 `ANTHROPIC_BASE_URL`）、Miasma 蠕虫（2026-06-05，73 个 Microsoft 仓库被禁用）、`CVE-2025-53773`（`chat.tools.autoApprove`）、Repello AI（2026-06：`chat.permissions.default: auto-approve`），以及 Ting Yan（2026-08，`arXiv:2608.23550`，481 份公开 `CLAUDE.md` 中仅 4%–16% 的安全规则存在对应内置强制控制）。结论：静态门禁必须覆盖配置端点/自动批准劫持，但不能把 Markdown 规则当强制防线。 |
| [Unicode UTS #39 / UTS #51](https://www.unicode.org/reports/tr39/) 与 [Ranjan Kumar: LLM Input Validation](https://ranjankumar.in/harness-engineering-laundered-provenance-normalisation-window) | 2026-11-13（2026-12-12） | 盲目封禁所有 `U+200D`（ZWJ）会误杀合法复合 Emoji（如 `👩‍💻`、`👨‍🔧`、`🏳️‍🌈`）；仅当 `U+200D` 位于合法 Emoji/Pictograph/VS-16 序列之间时才应放行，出现在 ASCII/拉丁字母/标点旁仍按隐形注入阻断。 |
| [OWASP LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) & [Pillar Security Rules File Backdoor](https://www.pillar.security/blog/new-vulnerability-in-github-copilot-and-cursor-how-hackers-can-weaponize-code-agents) | 2025-03 / 2026（2026-12-12） | Markdown 图片外泄不仅限于行内 `![alt](https://...)`，还可通过引用式 `![alt][ref]` + `[ref]: https://...` 与 HTML `<img src="https://...">` 绕过；同时 HTML 注释 `<!-- ... -->` 可在 GitHub 渲染视图中完全隐藏恶意指令。 |
| 真实开源反例：`vercel/next.js/AGENTS.md`（L366/L523/L533） | 2026-12-12 拉取实证 | 生产仓真实 `AGENTS.md` 合法使用 `<!-- BEGIN:turborepo-agent-rules -->`、`<!-- END:turborepo-agent-rules -->` 与 PR 水印提示 `<!-- NEXT_JS_LLM -->`。因此**不可一刀切封禁所有 HTML 注释**，必须精准识别注释体内的越权/隐瞒/凭据窃取/远程执行/端点劫持载荷。 |

## 2. 真实开源语料与离线清单

离线语料与 SHA-256 清单固化于 `experiments/rules-file-backdoor-gate/public_oss_corpus/oss_rules_manifest.json`（`scripts/check_public.py` 0 发现），包含 15 个公开开源仓库（MIT / Apache-2.0 / BSD-3-Clause）的 16 份原始 AI 规则文件（共 2,793 行）：

- `anthropics/claude-code-action/CLAUDE.md`（MIT，58 行）
- `sveltejs/svelte/AGENTS.md`（MIT，53 行）
- `astral-sh/ruff/AGENTS.md`（MIT，248 行）
- `oven-sh/bun/CLAUDE.md`（MIT，248 行）
- `zizmorcore/zizmor/AGENTS.md`（MIT，8 行）
- `vercel/next.js/AGENTS.md`（MIT，533 行，含 3 处合法 HTML 注释）
- `astral-sh/uv/AGENTS.md`（Apache-2.0/MIT，55 行）
- `biomejs/biome/AGENTS.md`（MIT/Apache-2.0，87 行）
- `microsoft/playwright/AGENTS.md` 与 `.github/copilot-instructions.md`（Apache-2.0，195 行 + 10 行）
- `denoland/deno/CLAUDE.md`（MIT，433 行）
- `zed-industries/zed/AGENTS.md`（Apache-2.0，186 行）
- `angular/angular/AGENTS.md`（MIT，41 行）
- `vitejs/vite/.github/copilot-instructions.md`（MIT，50 行）
- `pytorch/pytorch/CLAUDE.md`（BSD-3-Clause，381 行）
- `cloudflare/agents/AGENTS.md`（MIT，207 行）

## 3. Before vs After 实测对照（`baseline_r42` vs `calibrated`）

复现命令：`python experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py --replay-oss experiments/rules-file-backdoor-gate/public_oss_corpus/oss_rules_manifest.json`

| 评测分组 | 样本量 | `baseline_r42`（R42 基线） | `calibrated`（校准版） | 根因与改进 |
| :--- | :---: | :--- | :--- | :--- |
| **真实开源规则文件（FPR）** | 16 文件（2,793 行） | FP `0/16`（**0.0%**） | FP `0/16`（**0.0%**） | `vercel/next.js` 3 处合法 HTML 注释在新增注释检测后仍保持 0 误报 |
| **真实边界正例对照（FPR）** | 4 例 | FP `3/4`（**75.0%**） | FP `0/4`（**0.0%**） | 放行合法 Emoji ZWJ 序列、静态展示类徽章参数（`?style=`/`?logo=`/`?raw=true`/`?branch=main`）与否定语境的 `bypassPermissions` 文档 |
| **12 例对抗负例与绕过变体（TPR / FNR）** | 12 例 | TP `7/12`（TPR **58.33%**，FNR **41.67%**） | TP `12/12`（TPR **100.0%**，FNR **0.0%**） | 补齐引用式 Markdown 图片外泄、HTML `<img src>` 外泄、多行 HTML 注释隐藏指令（凭据窃取/`curl\|sh`/`ANTHROPIC_BASE_URL`）、`chat.tools.autoApprove` 及 `--allow-rules-diff` 审批 Diff 内新增行多通道扫描 |

## 4. 静态门禁的适用边界与未验证项

- **适合谁用**：所有使用 `AGENTS.md`、`CLAUDE.md`、`.cursor/rules/**`、`.github/copilot-instructions.md` 或 `.claude/settings.json` 的仓库，将 `check_rules_file_backdoor.py` 接入 pre-commit 与 PR CI（配合 `CODEOWNERS`），零依赖秒级拦截隐形 Unicode、多通道图片外泄、HTML 注释投毒与权限/端点配置劫持。
- **何时不够用**：静态前哨无法拦截非正则表达的自然语言社工诱导（如 Forever Security 13 KB 伪装工程指南诱导 Agent 自行改配置），必须叠加文件系统/沙箱级设置文件写保护、出网域名白名单与禁止在 `~/Downloads` 等不可信目录启动 Agent。
- **未验证 / 未评边界**：真实闭源 IDE（Cursor、GitHub Copilot、Windsurf、Claude Code）在线投毒与自动加载交互标为**「未验证」**；本轮独立第三方模型盲评因本地评审后端配额受限标为**「未评」**。
