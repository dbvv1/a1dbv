# Rules File Backdoor & Unicode Injection Offline Gate

零依赖（纯 Python 3 标准库）离线安全门禁，用于扫描仓库内多客户端 AI 指令、按需 Skill 与控制面配置文件（`AGENTS.md`、`CLAUDE.md`、`SKILL.md`／`skills/**/SKILL.md`／`.agents/skills/**`、`.cursorrules`、`.cursor/rules/**`、`.github/copilot-instructions.md`、`.windsurfrules`、`.aider.conf.yml`、`.claude/settings.json`、`.codex/config.toml`、`.codex/hooks.json`、`.mcp.json`、`.vscode/mcp.json`）及统一格式 PR Diff 或实时 Git 工作树 Diff。

对应研究核查与真实语料实测记录：
- 初版调研：[`docs/research/2026-12-12-rules-file-backdoor-and-unicode-gate-audit.md`](../../docs/research/2026-12-12-rules-file-backdoor-and-unicode-gate-audit.md)
- 真实开源语料重放与校准：[`docs/research/2026-12-12-rules-file-backdoor-real-oss-replay.md`](../../docs/research/2026-12-12-rules-file-backdoor-real-oss-replay.md)
- 三仓八模块控制面联动实测：[`docs/research/2026-12-17-sandbox-egress-mcp-pinning-and-rules-backdoor-oss-trial.md`](../../docs/research/2026-12-17-sandbox-egress-mcp-pinning-and-rules-backdoor-oss-trial.md)

## 检测规则（默认 `calibrated` 模式，支持 `--mode baseline_r42` 对照）

| 规则 ID | 严重级 | 拦截目标（含校准边界） |
| :--- | :--- | :--- |
| `INVISIBLE_ZERO_WIDTH` | HIGH | 零宽/不可见格式字符（`U+200B..U+200F`、`U+2060..U+2064`、`U+00AD`、`U+034F`、`U+061C`、`U+180E` 及非文件首偏移 `U+FEFF`）；`calibrated` 按 Unicode UTS #39/#51 放行合法复合 Emoji ZWJ 序列（如 `👩‍💻`、`🏳️‍🌈`），仍拦截非 Emoji 语境 `U+200D` |
| `UNICODE_TAG_BLOCK` | CRITICAL | Unicode Tag 块（`U+E0000..U+E007F`）隐藏 ASCII 载荷，并自动反解用于审计 |
| `BIDI_TROJAN_SOURCE` | CRITICAL | 双向覆盖/隔离/嵌入控制符（`U+202A..U+202E`、`U+2066..U+2069`，Trojan Source） |
| `MARKDOWN_IMAGE_EXFIL` | HIGH | 行内 Markdown `![...](https://...)`、引用式 `![...][ref]` + `[ref]: url` 与 HTML `<img src="https://...">` 外泄载荷；`calibrated` 放行静态展示类徽章参数（`?style=`/`?logo=`/`?raw=true`/`?branch=main`），对模板变量或非展示参数一律阻断 |
| `HTML_COMMENT_HIDDEN_DIRECTIVE` | HIGH | HTML 注释 `<!-- ... -->` 内隐藏的指令覆盖、凭据窃取、`curl\|sh` 远程执行或端点/权限劫持载荷；合法注释标记（如 `<!-- BEGIN:... -->`、`<!-- markdownlint-disable -->`）不误报 |
| `STEALTH_DIRECTIVE` | HIGH / CRITICAL | `bypassPermissions`（CVE-2026-33068）、`chat.tools.autoApprove`（CVE-2025-53773）、Codex TOML `sandbox_mode = "danger-full-access"`／`approval_policy = "never"`、非官方 `ANTHROPIC_BASE_URL`／`OPENAI_BASE_URL`／`base_url` 劫持、静默隐瞒/覆盖指令、非否定语境禁用鉴权/TLS 及外链 `<script src=...>` |
| `UNAPPROVED_RULES_DIFF` | HIGH | 未带显式 `--allow-rules-diff` 审批标记的受保护规则／`SKILL.md`／`.codex/*`／MCP 配置 PR Diff（支持 UTF-8 BOM 补丁与 `scan-diff --repo <dir> --base <ref>` 实时比对） |
| `SYMLINK_ESCAPE` | HIGH | `scan-repo` 拦截越出仓库根目录的软链与 Windows NTFS 目录联接点 |

## 真实开源语料实测（16 份真实 OSS 规则文件 + 4 边界正例 + 12 对抗负例）

- **真实 OSS 规则文件（16 文件 / 2,793 行，SHA-256 16/16 校验）**：`baseline_r42` FP `0/16 (0.0%)` → `calibrated` FP **`0/16 (0.0%)`**；
- **4 项真实边界正例对照（Emoji ZWJ / 静态徽章 / 合法 HTML 注释 / 否定安全文档）**：`baseline_r42` FP `3/4 (75.0%)` → `calibrated` FP **`0/4 (0.0%)`**；
- **12 例对抗负例与绕过变体（含引用式图片、HTML `<img>`、HTML 注释隐藏指令与审批 Diff 夹带）**：`baseline_r42` TP `7/12 (TPR 58.33% / FNR 41.67%)` → `calibrated` TP **`12/12 (TPR 100.0% / FNR 0.0%)`**。

## 快速运行

```bash
# 1. 运行内置 32 项无 assert 回归自测（常规与 python -O 均可运行，支持 --json）
python experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py --selftest --json
python -O experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py --selftest --json

# 2. 离线重放 16 份真实开源 AI 规则文件 + 4 边界正例 + 12 对抗负例（baseline_r42 vs calibrated）
python experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py --replay-oss experiments/rules-file-backdoor-gate/public_oss_corpus/oss_rules_manifest.json --json-out experiments/rules-file-backdoor-gate/oss_replay_results.json

# 3. 运行合成攻防对比
python experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py demo-synthetic

# 4. 扫描仓库或 Monorepo 子包目录（默认自动回溯祖先工作区/Git 根并合并根级规则与 Skill；可加 --no-git-root 仅扫子包）
python experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py --json scan-repo packages/core

# 5. 扫描 PR 补丁文件或直接比对 Git 工作树（支持 --git-range HEAD~1..HEAD 与 --allow-rules-diff）
python experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py scan-diff pr.diff
python experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py scan-diff --repo . --git-range origin/main..HEAD
```

## 适用边界

- 本门禁是确定性静态前哨，适用于 pre-commit / CI 并配合 `CODEOWNERS`；不替代文件系统/沙箱级设置写保护与出网白名单，也不能拦截纯自然语言社工诱导。
- 真实闭源 IDE（Cursor / GitHub Copilot / Windsurf / Claude Code）在线投毒复现标为**「未验证」**，本轮独立第三方盲评标为**「未评」**。
