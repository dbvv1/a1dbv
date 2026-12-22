# 选型探针、常驻上下文审计、离线排障与团队治理六模块跨仓实测（2026-12-17）

**结论（前三行）**：串联 `docs/25` 选型探针、`scripts/export_ai_config.py` 快照导出、`docs/03` 常驻上下文审计、`docs/17` 离线排障与未修改 `docs/18` 团队治理门禁在三座外部开源仓隔离工作树实测中，原版跨模块通过率仅 **`12/32`**（主验证 `8/24`、独立复用 `4/8`）。根因集中于三处契约断层：① `docs/25` 跨源 HTTP 重定向透传 `Authorization` 令牌、漏拦 `BUSL-1.1`/`CC-BY-NC-4.0`/`SSPL-1.0` 等非商用许可与超两年未归档停更仓；② `docs/03` 缺少 `--exclude`、符号链接逃逸防护、5 跳传递 `@import` 展开计费及 Gemini/Kiro 四端口径；③ `docs/17` 排障脚本漏检 `.gemini/settings.json`、`.kiro/hooks`、本地 Hook 脚本缺失及单文件 `--exclude` 计数。统一四端配置与边界契约后，**`32/32`（主验证 `24/24`、独立复用 `8/8`）全绿**，三仓未修改上游测试（`Python-Markdown` 183 项、`bottle` 123 项、`oil-ui` Node ESM + 67 项 Python 测试）全部通过。

## 1. 被测跨模块读者链路与受测对象

真实团队在引入外部开源候选并落地多客户端（Claude Code / Codex / Gemini CLI / Kiro）协作配置时，按顺序走完以下 6 个模块入口：

1. **开源候选一手元数据探针**：[`docs/25-ai-exploration.md`](../25-ai-exploration.md) §5.1 `probe_oss_candidates.py`
2. **显式清单配置导出与审阅提升**：未修改 [`scripts/export_ai_config.py`](../../scripts/export_ai_config.py)（`stage` → SHA-256 审阅标识 → `promote`）
3. **常驻上下文与启动开销静态审计**：[`docs/03-context-engineering.md`](../03-context-engineering.md) §4.7 `measure_context_footprint.py`
4. **工作区与关联 `git worktree` 离线排障**：[`docs/17-troubleshooting.md`](../17-troubleshooting.md) §0 `diagnose_workspace.py`
5. **团队共享配置 CI 治理门禁**：未修改 [`docs/18-team-adoption.md`](../18-team-adoption.md) `check_team_ai_governance.py`
6. **仓库级链接/锚点与公开卫生门禁**：未修改 `scripts/check_repo.py` 与 `scripts/check_public.py`

受测外部开源仓库（均采用 `git -c core.autocrlf=false` 隔离克隆与分离 `git worktree`，零触碰上游测试断言）：

| 角色 | 上游仓库与固定提交 | 语言与原生验证入口 |
|---|---|---|
| 主验证仓 A | `Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（BSD-3-Clause） | `python -m unittest tests.test_syntax.blocks.test_html_blocks tests.test_syntax.inline.test_emphasis`（183 tests） |
| 主验证仓 B | `bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（MIT） | `python -m unittest test.test_environ`（75 tests）+ `test.test_stpl`（48 tests） |
| 第二独立任务复用仓 C | `oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（MIT，Node.js ESM + Python） | `node --check skills/oil-motion-effect/scripts/spring.mjs` + `python -m unittest discover -s tests -p test_build_explorer.py`（67 tests） |

## 2. 修改前后（As-Is vs Updated）对照结果

| 检查组 | 覆盖断言（共 32 项） | 修改前（As-Is） | 修改后（Updated） | 关键根因与修复层级 |
|---|---|---:|---:|---|
| **G1. `docs/25` 选型探针**（`P01..P08`） | 跨源 302 重定向剥离 `Authorization`、`BUSL-1.1`/`CC-BY-NC-4.0`/`AGPL-3.0-only` 拦截、>730 天未归档停更识别、非 `http(s)` `html_url` 净化、追踪参数剥离与 404/非法 slug 退出码 | `4/8` | **`8/8`** | 自定义 `_SafeRedirectHandler` 阻断 `https→http` 降级并在跨源跳转时移除 `Authorization`/`Cookie`；补齐非商用 SPDX 集、`--forbid-copyleft`、`--max-stale-days`（默认 730 天）与 2 MiB 响应上限 |
| **G2. `docs/03` 常驻上下文审计 ↔ `export_ai_config.py`**（`P09..P16`） | `--exclude` 过滤归档夹具、`.claude` 符号链接/NTFS 联接逃逸拦截、`CLAUDE.md` 5 跳传递 `@import` 展开字节与 2 跳断链告警、`.gemini/GEMINI.md` + `.gemini/settings.json`（含 `trust: true`）、`.kiro/steering`（`always` vs `fileMatch`）与 `.kiro/settings/mcp.json`、`export_ai_config.py` `stage`+`promote` 往返 | `3/8` | **`8/8`** | 与 `docs/17`/`docs/18` 对齐 `--exclude` 与 `_scan_config_symlinks`；按 Claude Code 5 跳上限剥除代码块后统计传递 `@import` 体积；补齐 Gemini 32 KiB 预算与 Kiro Steering/MCP 口径 |
| **G3. `docs/17` 离线排障 ↔ 未修改 `docs/18` 治理同口径**（`P17..P24`） | `.gemini/settings.json`（`trust: true`、`httpUrl` 明文参数、缺失本地 Hook 脚本、32 KiB 预算）、`.kiro/hooks/*.kiro.hook` 与 `.cursor/mcp.json`、`.claude/settings.json` 与 `.codex/hooks.json` 缺失本地脚本及 HTTP Hook 明文凭据、`.agents` 联接逃逸、单文件 `--exclude` 过滤 Codex 预算与 2 跳 `@import` 断链、关联 `git worktree` `.codex/hooks.json` 盲区 | `2/8` | **`8/8`** | 在 `docs/17` 补齐 `_verify_hook_command_target`、Gemini/Kiro/Cursor MCP 与 Hook 诊断、文件级 `_is_excluded` 过滤及 5 跳传递 `@import` 核查，消除“`docs/18` 阻断而 `docs/17` 报 0 告警”的排障盲区 |
| **G4. 第二独立复用（Node.js `oil-ui` 分离工作树）**（`R01..R08`） | `oil-ui` vs `SSPL-1.0` 选型对照、多端故障注入被 `docs/03`/`docs/17`/未修改 `docs/18` 同步检出、安装真实 `guard_tool.py` 修复后三工具同步退出 `0`、`export_ai_config.py` 导出放行与含密钥拦截、关联 worktree `.codex/hooks.json` 同步、上游 Node ESM + Python 67 项单测 | `3/8` | **`8/8`** | 跨语言多端工作树零特例复用同一套 `--exclude`、Hook 脚本定位与导出白名单契约 |
| **合计** | 主验证 `24` 项 + 第二独立复用 `8` 项 | **`12/32`** | **`32/32`** | 耗时：修改前 `15.633s`，修改后 `18.073s` |

## 3. 证据分层与未验证边界

- **本仓模拟服务端／故障注入自测**：`G1` 使用本地双端口 HTTP 服务模拟 GitHub REST API、跨源 `302` 重定向接收端、非商用 SPDX 与 `javascript:` 脏 URL，验证客户端重定向剥权与风险标记逻辑，**未消耗公网 GitHub REST API 配额**。
- **他仓隔离工作树实做**：`G2`–`G4` 在 `Python-Markdown@748c156`、`bottle@4bf4816` 与 `oil-ui@6abfc51` 真实隔离克隆及关联 `git worktree` 上端到端执行 `docs/03`、`docs/17`、未修改 `docs/18`、未修改 `scripts/export_ai_config.py` 及三仓原生测试套件。
- **他仓采用**：`0`（尚未向上游仓库提交或合入配置）。
- **未验证边界**：① `docs/03` 启动 token 估算基于静态字节与 5 跳 `@import` 文件体积，不含运行时 MCP `tools/list` JSON Schema 动态展开及多字节分词器精确差异；② `docs/25` SPDX 字段依赖 GitHub license 识别器，遇到 `NOASSERTION`/`OTHER`、双许可或子模块异构许可仍须人工审阅 `LICENSE` 全文；③ 闭源宿主 CLI 新版本在线自动压缩与云端托管策略覆盖行为不在本离线实测覆盖范围内。
