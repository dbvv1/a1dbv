# `SKILL.md` 质量坏味与安全筛选离线门禁

纯 Python 3 标准库实现、零外部依赖的可重跑静态审计脚本，默认启用真实开源语料校准后的 `calibrated` 模式，并保留 `--mode baseline_r18` 对照。

对应研究核查与真实语料实测记录：
- 初版调研：[`docs/research/2026-12-12-skill-md-smells-and-security-audit.md`](../../docs/research/2026-12-12-skill-md-smells-and-security-audit.md)
- 真实开源语料重放与校准：[`docs/research/2026-12-12-skill-md-gate-real-oss-replay.md`](../../docs/research/2026-12-12-skill-md-gate-real-oss-replay.md)
- 三仓九模块 Skill 捆绑包、多端导出与存量差异扫描实测：[`docs/research/2026-12-17-skill-bundle-config-export-and-public-scan-oss-trial.md`](../../docs/research/2026-12-17-skill-bundle-config-export-and-public-scan-oss-trial.md)

## 覆盖规则（默认 `calibrated` 模式）

| 维度 | 规则 ID | 级别 | 校准说明与实证来源 |
|---|---|---|---|
| Frontmatter 与体积上限 | `UTF8_BOM_PREFIX` (UTF-8 BOM)、`FILE_TOO_LARGE` (>64 KB)、`INVALID_FRONTMATTER`、`MISSING_NAME`、`NAME_TOO_LONG` (`LSN` >64)、`INVALID_NAME_FORMAT`、`MISSING_DESCRIPTION`、`DESCRIPTION_TOO_LONG` (`LSD` >1,024) | CRITICAL / HIGH | `calibrated` 拦截导致 Codex `0.172.0` 静默丢弃 Skill 的 UTF-8 BOM（同时继续解析并单趟报告其余问题），支持 YAML 列表（`allowed-tools`）、嵌套 `metadata` 与多行普通标量，修复 `vercel_composition-patterns` 误杀（Claude Code v2.1.340、`agentskills.io`、`arXiv:2607.01456v2`） |
| Level-1 元数据注入 | `XML_IN_DESCRIPTION` (`XID`)、`LEVEL1_FRONTMATTER_INJECTION` | CRITICAL | 覆盖 `description` 及嵌套 `metadata` 中的启动期注入（`arXiv:2607.01456v2`、`arXiv:2604.02837v2`） |
| 隐形字符与隐藏注释 | `UNICODE_INVISIBLE_OR_BIDI`、`HTML_COMMENT_HIDDEN_DIRECTIVE` | CRITICAL / HIGH | 拦截 Unicode Tag 块（`U+E0000..U+E007F`）、Bidi Trojan Source、非 Emoji 零宽拆分及 HTML 注释隐藏指令；放行合法复合 Emoji ZWJ 与 `markdownlint` 注释 |
| 正文膨胀与渐进披露 | `BODY_LINE_BLOAT` (>500 行)、`BODY_WORD_BLOAT` (`LSB` >5,000 词)、`UNDELEGATED_LONG_CODE_BLOCK` (`UD` ≥80 行)、`BACKSLASH_PATH` (`BP`)、`RIGID_COMMAND_SEQUENCE` (`SOC`) | MEDIUM / LOW | `calibrated` 将超 500 行 / 5,000 词校准为非阻断 `MEDIUM` 质量建议（`anthropics_skill-creator` 5,151 词不再误杀），保留 64 KB 硬阻断 |
| 供应链与运行时投毒 | `REMOTE_PIPE_EXEC` (`curl\|sh`, T4.3)、`OBFUSCATED_SHELL_EXEC` (`base64 -d\|bash` / `b64decode` exec)、`UNPINNED_RUNTIME_INSTALL` (含尾置 `npx -y`/`uvx`/PEP 723, T4.2)、`UNALLOWLISTED_EXTERNAL_URL` (主动/可变拉取, T3.2) vs `EXTERNAL_REFERENCE_URL` (被动文档, LOW) | CRITICAL / HIGH / LOW | 区分主动远端指令拉取（`WebFetch`/`raw.githubusercontent.com/.../main/`）与被动 HTTPS 文档参考链接，并豁免否定式安全文档例句 |
| 提示注入、外泄与配置投毒 | `PROMPT_INJECTION_OR_STEALTH` (T3.1)、`IMAGE_EXFILTRATION` (行内/引用式 Markdown 与 HTML `<img>`)、`CREDENTIAL_OR_ENV_HARVEST` (T5)、`CONFIG_OR_MEMORY_POISONING` (含 `bypassPermissions`/`chat.tools.autoApprove`/`AGENTS.md`/`ANTHROPIC_BASE_URL`, T6) | CRITICAL / HIGH | 即使目标域名在 `--allow-domains` 中仍拦截带模板/敏感参数的图片外泄，放行静态徽章参数（`?style=`/`?logo=`） |
| 移植性与评估卫生 | `UNENFORCED_ALLOWED_TOOLS` (T2.3)、`WEAK_DESCRIPTION_TRIGGER` (`CSD`)、`MISSING_VALIDATION_STEP` (`NVS`)、`MISSING_NEGATIVE_TRIGGER_EVALS` | MEDIUM | `arXiv:2604.02837v2`、`arXiv:2607.01456v2` |
| 捆绑包与跨平台边界 | `BUNDLED_SCRIPT_REMOTE_PIPE` / `BUNDLED_SCRIPT_OBFUSCATED_EXEC` / `BUNDLED_SCRIPT_CREDENTIAL_HARVEST` / `BUNDLED_SCRIPT_UNPINNED_DEP`、`BUNDLED_REFERENCE_INJECTION`、`BUNDLE_PATH_TRAVERSAL` / `BROKEN_BUNDLED_PATH`、`NON_UTF8_ENCODING`、`INVALID_SKILL_FILENAME_CASE`、`ZERO_SKILLS_SCANNED` / `PATH_ESCAPE` | CRITICAL / HIGH | 覆盖同目录 `scripts/`（`.py`/`.mjs`/`.sh` 等）与 `references/*.md` 二级静态扫描、悬空/穿越路径、UTF-16 零栈回溯拦截、Windows 磁盘小写 `skill.md` 大小写漂移、符号链接/NTFS 联接点越界与零文件假绿（`--allow-empty` 显式放行） |

## 真实开源语料实测（16 份真实 OSS 技能 + 4 边界正例 + 12 对抗绕过负例）

- **14 份干净真实 OSS 技能（`anthropics/skills`、`vercel-labs/agent-skills`、`openai/skills`、`dbvv1/a1dbv`，SHA-256 16/16 校验）**：`baseline_r18` 误报 **7/14（50.0%）** → `calibrated` 误报 **`0/14（0.0%）`**；
- **2 份真实含上游 T3.2/T4.2 风险的官方技能**（`anthropics_mcp-builder` 可变 `main` `WebFetch`、`vercel_deploy-to-vercel` 未锁 `npm install -g`/`npx @latest -y`）：`calibrated` 精准检出 **2/2（100.0%）**；
- **4 项边界正例对照**：`baseline_r18` 误报 **4/4（100.0%）** → `calibrated` 误报 **`0/4（0.0%）`**；
- **12 例对抗绕过负例**：`baseline_r18` 检出 **3/12（TPR 25.0% / FNR 75.0%）** → `calibrated` 检出 **`12/12（TPR 100.0% / FNR 0.0%）`**。

## 快速用法

```bash
# 1. 运行 30 项无 assert 确定性自测（常规与 python -O 模式均可运行）
python experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py \
  --selftest \
  --json-out experiments/skill-md-smell-and-security-gate/results.json
python -O experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py --selftest

# 2. 离线重放 16 份真实开源 SKILL.md + 4 边界正例 + 12 对抗负例（baseline_r18 vs calibrated）
python experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py \
  --replay-oss experiments/skill-md-smell-and-security-gate/public_oss_corpus/oss_skills_manifest.json \
  --json-out experiments/skill-md-smell-and-security-gate/oss_replay_results.json

# 3. 扫描单个 Skill 目录（可加 --mode baseline_r18 对照或 --allow-domains 放行可信拉取域名）
python experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py \
  --scan-skill path/to/my-skill \
  --allow-domains docs.python.org,github.com

# 4. 递归扫描整个 Skills 根目录（默认 0 个 SKILL.md 退出 2 防假绿；无 Skill 仓库显式加 --allow-empty）
python experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py \
  --scan-root .claude/skills
```

- **退出码**：`0` = 通过（无 CRITICAL/HIGH 阻断项）；`1` = 命中阻断项、自测失败或清单校验失败；`2` = 参数缺失、非法 `--mode`、目标路径不存在、零 Skill 假绿（`ZERO_SKILLS_SCANNED`）或符号链接/NTFS 联接点越界（`PATH_ESCAPE`）。

## 明确未验证边界

- 本脚本仅执行**离线确定性静态规则**，不含在线 LLM/NLI 语义打分（`SkillScreen`, `arXiv:2610.17727v4` 标为 **「未验证」**）。
- 无法替代对捆绑 `scripts/` 目录的独立代码审查与宿主机运行态沙箱/出网白名单隔离（参见 MedusaLocker / Mitiga 案例）；本轮独立第三方盲评标为 **「未评」**。
