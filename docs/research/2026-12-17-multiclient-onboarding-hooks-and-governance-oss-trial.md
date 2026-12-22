# 多端仓库准入、运行时 Hook 防穿透与配置导出 7 模块真实仓库实测（2026-12-17）

**结论 1（跨 7 模块准入链路断层与修复）**：团队按原样指南将 `docs/24` 架构分层检查器、`docs/01-agents` Gemini CLI / Kiro 运行时 Hook 与 `docs/18` PR CI 配置治理门禁接入真实 Python 与 Node.js ESM 仓库时，32 项端到端探针仅过 **`14/32`**（主试验 `11/24`、第二独立任务 `3/8`）；合并根因修复后 **`32/32`** 全通过，且零胶水直通**未修改**的 `scripts/check_repo.py`、`scripts/check_public.py`、`scripts/export_ai_config.py` 与 `scripts/prepare_git_delivery.py`。
**结论 2（高频隐蔽失真点）**：① `docs/24` `check_arch_invariants.py` 在纯 JS/ESM 或仅含模板文件的目录静默扫 `0` 文件仍退 `0`（假绿），且漏检 Python 相对导入 `from .. import db_store`、`import_module(name=...)` 与 JS/ESM 数据库直连；② Gemini CLI `guard_tool.py` 遇 UTF-8 BOM `stdin` 直接 `rc=2` 误锁正常调用，却放过 `.env.production`、跨端控制面（`.claude`/`.codex`/`.mcp.json`）、`multi_edit` 数组与 `cp`/`rm`/`python -c` 改写自身 Hook；③ Kiro `kiro_pre_tool_guard.py` 遇分号拼接 `cat .env; echo done`、`python3 -c "open('.env')..."` 及修改 `.kiro/hooks/*.json` 自身配置全部漏放；④ `docs/18` `check_team_ai_governance.py` 未覆盖 `.gemini/settings.json`（`httpUrl` 凭据与 `trust: true` 免审越权）、`GEMINI.md` 预算、`.kiro/hooks/*.json` 及仓库本地 Hook 脚本缺失校验。
**结论 3（适用边界与证据分级）**：本轮属本仓脚本回归（样板自测）+ 三座外部真实仓库隔离 worktree 端到端实测（他仓实做），**他仓采用 = 0**；本地双 CLI 处周配额 `429` 冷却窗口，**独立第三方盲评 = 未评（`UNREVIEWED`）**，各商用客户端宿主内建沙箱的线上调度不由此离线门禁代证。

## 1. 测试对象与跨模块链路

- **主试验仓库（24 项探针，`A1–A6`、`B1–B8`、`C1–C10`）**：`bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（`test.test_environ` 75 项单测）与 `Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（`test_html_blocks` + `test_emphasis` 183 项单测）。
- **第二独立任务复用（8 项探针，`R1–R8`）**：`oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（Node.js `v22.23.2` ESM `node --check skills/oil-motion-effect/scripts/spring.mjs` + `test_build_explorer.py` 67 项单测）。
- **串联的 7 个模块（后 4 项为完全未修改的仓库实际入口）**：
  1. [`docs/24-community-workflows.md`](../24-community-workflows.md) `check_arch_invariants.py`
  2. [`docs/01-agents/gemini-cli.md`](../01-agents/gemini-cli.md) `.gemini/hooks/guard_tool.py`
  3. [`docs/01-agents/ide-and-others.md`](../01-agents/ide-and-others.md) `scripts/kiro_pre_tool_guard.py`
  4. [`docs/18-team-adoption.md`](../18-team-adoption.md) `scripts/check_team_ai_governance.py`
  5. **未修改** `scripts/check_repo.py`
  6. **未修改** `scripts/check_public.py` + **未修改** `scripts/export_ai_config.py`（`stage` + `promote`）
  7. **未修改** `scripts/prepare_git_delivery.py`

## 2. 原样指南（`before`）vs 修复后指南（`after`）逐组结果

| 检查组 | 关键探针与暴露的真实失效（`before`） | 根因修复（`after`） | `before` | `after` |
| :--- | :--- | :--- | :---: | :---: |
| **Group A**（`docs/24` 架构不变量 AST/ESM 检查器，`A1–A6`） | `A2` 不支持 `--forbid` 自定义内部 DB 包、漏检 `from .. import db_store` 与 `aiosqlite`；`A3` 纯 `.tpl` 空源码目录静默退 `0` 假绿；`A4` `--ui-dir ../outside` 与目录内软链/NTFS Junction 越界退 `0`；`A5` `import_module(name='sqlite3')` 与 `__import__('psycopg'+'2')` 漏放 | 新增 `--forbid`、双栈扫描 Python AST 与去注释 JS/TS `import`/`require`/`import()`；解析相对 `from .. import <alias>`、关键字 `name=` 与字符串常量拼接；阻断 `--root` 越界与目录内软链/Junction；0 源码文件默认 `rc=2` 闭锁并输出实际扫描文件数 | `2/6` | **`6/6`** |
| **Group B**（`docs/01-agents` Gemini CLI & Kiro 运行时 Hook，`B1–B8`） | `B1` `guard_tool.py` 遇 UTF-8 BOM `stdin` 抛异常 `rc=2` 误锁合法编辑；`B2` 漏放 `.env.production`、`.claude`/`.codex`/`.mcp.json`、大写 `.GEMINI`、`edits[]` 与 Junction（`0/7`）；`B3` 漏放 `cp`/`>`/`rm`/`python3 -c` 改写 `.gemini` 与 `.env`（`0/4`）；`B5` Kiro Hook 遇 `cat .env; echo done`、`cd tests/locked; rm` 与 `python3 -c "open('.env')..."` 漏放；`B6` Kiro Hook 允许自改 `.kiro/hooks/*.json` 与 `kiro_pre_tool_guard.py`（`0/6`） | 两端统一 `utf-8-sig` 解码、`NFC(NFD(seg).casefold())` 归一化、软链/Junction 真实目标复核与 `edits[]`/`changes[]`/`files[]` 递归提取；补齐跨端控制面（`.git`/`.claude`/`.codex`/`.gemini`/`.kiro`/`.agents`/`.github/workflows`/`.mcp.json`）与 `.env*`（保留 `.env.example`/`.sample`/`.template`/`.dist`）；用 `shlex(..., punctuation_chars=";&|()")` 切分复合命令并提取 `-c`/`-e` 内联引号字面量，保留 `echo`/`git commit -m` 正文免误杀 | `3/8` | **`8/8`** |
| **Group C**（`docs/18` 团队 PR CI 门禁 → 未修改四脚本，`C1–C10`） | `C1` 未扫描 `.gemini/settings.json`（漏放 `httpUrl` 敏感查询参数、`trust: true` 免审越权、`AIza...` 密钥）、`GEMINI.md` 超 `32 KiB` 预算及 `.mcp.json` `--api-key=` 明文参数；`C2` `.claude/settings.json` 或 `.kiro/hooks/*.json` 引用的仓库本地 Hook 脚本缺失时仍报 `ok`；`C3` `.claude` 指向仓外软链/Junction 未拦截；`C6` `.gemini` 密钥泄漏未与 `check_public.py` 对齐 | 新增 `check_gemini_and_kiro`（`GEMINI.md` 预算、`.gemini/settings.json` `httpUrl`/`trust: true`/`env`、`.kiro/hooks/*.json`）、扩展 `SECRET_VALUE_RE`（`AIza`/`glpat-`/`xox*`/JWT/`Basic`）与 `--api-key=` 参数检查、校验配置路径零软链/Junction，并核验四端 Hook 命令引用的仓库本地脚本真实存在；四端干净接入 `bottle` 与 `Python-Markdown` 后直通未修改 `check_repo`、`check_public`、`export_ai_config`（`stage`+篡改拦截+`promote`）与 `prepare_git_delivery` | `6/10` | **`10/10`** |
| **Reuse R1–R8**（Node.js `v22.23.2` ESM `oil-ui@6abfc51` 第二独立任务） | `R1` 纯 `.js` 目录 `skills/oil-motion-effect/assets` 无文件计数且空目录退 `0`；`R2` `.mjs` 中 `better-sqlite3` / `mysql2/promise` / `await import('internal-db-client')` 漏检；`R3–R5` Gemini/Kiro Hook 与 `.gemini/settings.json` 缺失 Hook 脚本漏检 | 同一版修复无需二次特判：准确扫描 `oil-ui` 2 个 `.js` 资产文件并拦截 `.mjs` 三种 DB 导入（忽略 `//` 注释），四端配置接入与 `node --check` + `test_build_explorer` + 未修改四脚本导出/交付全过 | `3/8` | **`8/8`** |
| **合计** | `before` 耗时 `20.462s` | `after` 耗时 `18.4s`（零未清理临时目录） | **`14/32`** | **`32/32`** |

## 3. 何时适用与何时不适用

- **何时适用**：同时存在 Claude Code、Codex、Gemini CLI 或 Kiro 使用者的多客户端团队仓库，在 PR CI 中做亚秒级共享配置准入（防规则超 `32 KiB` 静默截断、防 `url`/`httpUrl`/`args` 明文凭据与 `trust: true` 入库、防漏拷本地 Hook 脚本）并在本地编辑器/CLI 层阻断控制面自改与 UI 层越层直连 DB。
- **何时不适用 / 未验证边界**：① `guard_tool.py` 与 `kiro_pre_tool_guard.py` 属于客户端工具层防误触围栏，不能替代容器/OS 级只读挂载与服务端 Managed Policy；② `check_arch_invariants.py` 的 JS/TS 扫描采用去注释静态导入匹配，不解析运行时动态拼接模块名或 TypeScript `tsconfig.json` `paths` 复杂别名映射；③ **他仓采用 = 0**，**独立盲评 = 未评（`UNREVIEWED`）**。
