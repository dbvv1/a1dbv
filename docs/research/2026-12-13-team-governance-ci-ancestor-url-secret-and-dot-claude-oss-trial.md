# 团队 AI 配置治理门禁双仓实测：CI 父目录绕过、MCP URL/回退凭据与 `.claude/CLAUDE.md` 对齐

1. 在 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 两个外部开源仓隔离副本上原样提取运行 `docs/18-team-adoption.md` 的 `check_team_ai_governance.py` 并对照 `docs/17-troubleshooting.md` 的 `diagnose()`，复现 4 类真实故障，修改前后通过率由 **`2/12` 升至 `12/12`**。
2. 4 类实测缺陷分别是：(a) 仓库检出在含 `build/` 或 `dist/` 的 CI 父目录时，`max_codex_chain_bytes` 用绝对路径 `p.parts` 过滤导致子目录 `AGENTS.md` 被整段跳过（`18,514 B` 放行 vs `docs/17` 实测 `37,227 B` 超限）；(b) `.mcp.json` 中 `url` 携带明文查询参数与 `${VAR:-明文}` 默认回退凭据均被静默放行；(c) 合法 `"Authorization": "token ${GITHUB_TOKEN}"` 因仅放行 `Bearer` 被误报拦截；(d) 官方项目记忆 `.claude/CLAUDE.md`（`37,417 B`）被漏算为 `0 B`。
3. 有效修复已回写 `docs/18-team-adoption.md` 读者入口并原样提取复跑全绿；**他仓采用 = 0**，**独立盲评 = 未评**，真实企业 CI 托管运行器与多级子目录 `CLAUDE.md` 聚合策略仍标为未验证边界。

## 1. 实测入口与对照设计

- **真实读者任务**：团队在既有开源仓接入 `docs/18-team-adoption.md` 的 PR CI 治理门禁，并与 `docs/17-troubleshooting.md` 离线排障脚本交叉核对。
- **被测仓库**：`ai/nanoid@ca08cb0`（Node.js）与 `bottlepy/bottle@4bf4816`（Python），各在临时目录构造 6 组隔离场景（共 12 组），原样提取文档代码块分别执行修改前（OLD）与修改后（NEW）版本。

## 2. 修改前后双仓对比结果（`OLD 2/12 -> NEW 12/12`）

| 场景（双仓各 1 组） | 预期退出码 | `nanoid` OLD → NEW（耗时） | `bottle` OLD → NEW（耗时） | 根因与跨模块对照 |
|---|---:|---|---|---|
| `S1` `ci/build/<repo>` 父目录下 `root + subpkg/AGENTS.md`（`37,227 B`） | `1` | `rc=0` (`18,514 B`, `0.063s`) → `rc=1` (`37,227 B`, `0.057s`) | `rc=0` (`18,514 B`, `0.058s`) → `rc=1` (`37,227 B`, `0.059s`) | 旧版用绝对路径 `p.parts` 误命中父目录 `build`；`docs/17` 同期检出 `37,227 B` (`rc=1`) |
| `S2` `.mcp.json` `url` 查询串含合成明文凭据 | `1` | `rc=0` (`0.057s`) → `rc=1` (`0.058s`) | `rc=0` (`0.057s`) → `rc=1` (`0.061s`) | 旧版 `check_mcp_file` 未检查 `srv.get("url")` |
| `S3` `.mcp.json` `env` 使用 `${GITHUB_TOKEN:-<合成回退凭据>}` | `1` | `rc=0` (`0.062s`) → `rc=1` (`0.056s`) | `rc=0` (`0.058s`) → `rc=1` (`0.063s`) | 旧版 `ENV_PLACEHOLDER_RE` 无条件豁免 `(?::-[^}]*)?` |
| `S4` `.mcp.json` `headers` 使用合法 `token ${GITHUB_TOKEN}` | `0` | `rc=1` (`0.057s`) → `rc=0` (`0.059s`) | `rc=1` (`0.059s`) → `rc=0` (`0.059s`) | 旧版仅放行 `Bearer`，误杀标准 `Token`/`Basic`/`ApiKey` 占位符 |
| `S5` `.claude/CLAUDE.md` 超限（`37,417 B > 32,768 B`） | `1` | `rc=0` (`0 B`, `0.075s`) → `rc=1` (`37,417 B`, `0.058s`) | `rc=0` (`0 B`, `0.066s`) → `rc=1` (`37,417 B`, `0.059s`) | 旧版仅读根 `CLAUDE.md`，与 `docs/03` 和 `docs/17` 口径不一致 |
| `S6` 良性对照组（`AGENTS.md` + `.claude/CLAUDE.md` + `Bearer` 占位符） | `0` | `rc=0` (`0.055s`) → `rc=0` (`0.055s`) | `rc=0` (`0.061s`) → `rc=0` (`0.062s`) | `docs/17` `diagnose()` 同步 `rc=0`，0 误报 |

## 3. 分层实证与适用边界

- **他仓实做**：上述 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 12 组隔离 A/B 实跑（`OLD 2/12 -> NEW 12/12`），修复回写后从 `docs/18-team-adoption.md` 原样提取再跑 E2E 复验 `12/12 PASS`。
- **样板自测**：本仓纯 CPU 门禁（`unittest tests/test_check_repo.py`、`scripts/check_repo.py`、`scripts/check_public.py`、`git diff --check`）全部通过。
- **他仓采用**：`0`（仅双外部开源仓隔离副本本地实测，尚无外部项目在生产 CI 正式采用）。
- **独立盲评**：`未评`。
- **未验证边界**：① 仅统计根 `CLAUDE.md` 与 `.claude/CLAUDE.md` 的常驻合计字节，未覆盖按需加载的子目录 `CLAUDE.md` 累积预算；② URL 凭据正则仅拦截常见明文格式、userinfo 与敏感查询键，不能替代专用密钥扫描器（如 `gitleaks`）；③ 真实托管 CI runner 环境变量注入与服务端 Managed Settings 策略尚未在线验证。

**依据**：`docs/18-team-adoption.md`、`docs/17-troubleshooting.md` 与 `docs/03-context-engineering.md` 原文实现对照及 2026-12-13 双外部开源仓本地隔离实测。
