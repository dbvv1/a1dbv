# 上下文固定税、排障与团队治理三模块口径对齐双仓实测（`docs/03` + `docs/17` + `docs/18`）

1. 在 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 两个外部开源仓隔离副本上，用同一套真实配置状态串联实跑 `docs/03-context-engineering.md`（`measure_context_footprint --strict`）、`docs/17-troubleshooting.md`（`diagnose`）与 `docs/18-team-adoption.md`（`run_governance`），修改前 `docs/03` 与另外两模块在 4 类场景上结论冲突，修改后通过率由 **`2/10` 升至 `10/10`** 且三模块退出码与字节统计完全一致。
2. 4 类实测分歧为：(a) 根目录同时存在 `AGENTS.override.md` 与超限旧 `AGENTS.md` 时，旧版 `docs/03` 双算两份文件并误报 `rc=1`（`docs/17`、`docs/18` 均为 `rc=0`）；(b) `root + subpkg/AGENTS.md` 链合达 `37,227 B > 32 KiB` 时，旧版 `docs/03` 漏报（`rc=0`），`docs/17` 与 `docs/18` 均拦下（`rc=1`）；(c) Skill YAML frontmatter 超过 Claude Code v2.1.340+ `64 KB` 硬上限时，旧版 `docs/03` 漏报（`rc=0`）；(d) `.mcp.json` 根节点为数组 `[]` 时旧版 `docs/03` 静默通过（`rc=0`），且输出中文 `boundary_note` 前未配置 UTF-8 流重编码。
3. 有效修复已回写 `docs/03-context-engineering.md` 并完成原样提取复跑与本仓纯 CPU 门禁全绿；**他仓采用 = 0**，**独立盲评 = 未评**，真实运行时 MCP `tools/list` schema 展开与多字节精确分词仍标为未验证边界。

## 1. 修改前后三模块同态对照结果（`OLD 2/10 -> NEW 10/10`）

| 场景（双仓各 1 组） | 预期 / `d17` / `g18` | `nanoid` `docs/03` OLD → NEW（耗时） | `bottle` `docs/03` OLD → NEW（耗时） | 根因与修复 |
|---|---:|---|---|---|
| `S1` 根 `AGENTS.override.md` 覆盖 `36 KiB` `AGENTS.md` | `0` / `0` / `0` | `rc=1` (`0.117s`) → `rc=0` (`0.101s`) | `rc=1` (`0.084s`) → `rc=0` (`0.077s`) | 存在 `AGENTS.override.md` 时忽略同目录 `AGENTS.md`，消除双算与误报 |
| `S2` `root + subpkg/AGENTS.md` 链 `37,227 B > 32 KiB` | `1` / `1` / `1` | `rc=0` (`0.104s`) → `rc=1` (`0.123s`) | `rc=0` (`0.066s`) → `rc=1` (`0.072s`) | 补齐子目录 Codex 规则链汇总并输出 `codex_max_chain_bytes`（三模块均为 `37,227 B`） |
| `S3` `.claude/skills/heavy/SKILL.md` frontmatter `> 64 KB` | `1` / `1` / `1` | `rc=0` (`0.152s`) → `rc=1` (`0.130s`) | `rc=0` (`0.071s`) → `rc=1` (`0.069s`) | 补齐 `CLAUDE_FM_LIMIT_BYTES = 64 * 1024` 预警 |
| `S4` `.mcp.json` 根节点为非对象数组 `[]` | `1` / `1` / `1` | `rc=0` (`0.122s`) → `rc=1` (`0.219s`) | `rc=0` (`0.064s`) → `rc=1` (`0.072s`) | 补齐 `not isinstance(data, dict)` 校验与 `stdout/stderr` UTF-8 重编码 |
| `S5` 良性对照组（`AGENTS.md` + `.claude/CLAUDE.md` + scoped rule + `.mcp.json`） | `0` / `0` / `0` | `rc=0` (`0.099s`) → `rc=0` (`0.105s`) | `rc=0` (`0.074s`) → `rc=0` (`0.069s`) | 三模块全 `0` 误报，`scoped_rules_count=1` |

## 2. 分层实证与适用边界

- **他仓实做**：在 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 两个外部开源仓完成 10 组三模块同态 A/B 实跑（`OLD 2/10 -> NEW 10/10`），回写后原样提取三脚本复跑全绿。
- **样板自测**：本仓纯 CPU 5 步复核（原样三模块 E2E、`unittest tests/test_check_repo.py`、`check_repo.py`、`check_public.py`、`git diff --check`）全部通过。
- **他仓采用**：`0`（仅双外部开源仓本地隔离实做，尚无外部项目正式采用）。
- **独立盲评**：`未评`。
- **未验证边界**：静态估算仅覆盖文件字节与规则结构，不含运行时 MCP `tools/list` schema 展开开销、不同模型 tokenizer 的精确多字节分词系数，以及真实客户端会话中动态加载的按需规则与自动记忆截断行为。

**依据**：`docs/03-context-engineering.md`、`docs/17-troubleshooting.md`、`docs/18-team-adoption.md` 原文实现及 2026-12-13 双外部开源仓本地隔离同态实测。
