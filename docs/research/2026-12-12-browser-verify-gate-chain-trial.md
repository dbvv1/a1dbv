# 跨模块真实任务试跑：浏览器验证令牌与 Healer 反假绿门禁（`docs/04` + `docs/23` → `browser-verify-token-and-healer-gate`）

> **结论（先看这里）**：按 `docs/04` 与 `docs/23` 路径实跑修改前的 `check_browser_verify_gate.py`（输入涵盖本仓开源 Playwright MCP 配置快照、VS Code JSONC `servers` 配置及 Healer 注释绕过/良性注释场景），10 项验证仅过 **`3/10`（`0.996s`）**：VS Code `.vscode/mcp.json`（JSONC + 顶层 `"servers"`）直接崩溃或漏检；Healer 把 `expect(...)` 改成 `// expect(...)` 可 **100% 绕过 `HEALER_DELETED_ASSERTION` 与 `SPEC_ZERO_ASSERTIONS`**；良性注释提到 `test.skip()` 却被误报 `BLOCK`；缺失/非法输入抛出裸 traceback。补齐引号感知 JS/TS 与 JSONC 注释剥离、`"servers"` 兼容及 CLI fail-closed 后，10 项验证升至 **`10/10`**（`1.027s` / `python -O` `1.019s`），内置自测扩至 `20/20`。

> 核实日期：2026-12-12 · 证据层级：本仓开源 Playwright MCP 配置快照 + Healer 注释绕过/边界离线实测；**外部仓库采用：`0`**；**独立盲审：未评（`UNREVIEWED`）**；在线云端 LLM 配对账单与生产 Web 应用 Healer 误修率标为 **「未验证」**。

## 1. 读者入口与跨模块任务设计

- **跨模块读者路径**：[`docs/04-mcp.md`](../04-mcp.md) + [`docs/23-browser-verification.md`](../23-browser-verification.md)（§2 与 §6）→ [`experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py`](../../experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py)。
- **任务 1（真实开源 MCP 配置与 VS Code JSONC 边界）**：复用 [`experiments/mcp-tool-pinning-and-oauth-gate/oss_corpus/`](../../experiments/mcp-tool-pinning-and-oauth-gate/oss_corpus/manifest.json) 中真实开源 Playwright MCP 配置（`oss_10_playwright_stdio_cfg.json`、`oss_11_playwright_vscode_cfg.json`）及带 `//` 注释与顶层 `"servers"` 的 VS Code `.vscode/mcp.json` 遗留配置。
- **任务 2（Healer 注释绕过、良性注释误报与 CLI fail-closed 边界）**：验证 Healer 注释掉 `expect(...)` / `page.on('pageerror')`、开发者在注释中写防呆提醒、缺失文件、非对象 JSON 数组与 `--budget --steps 0`。

## 2. 修改前后实测对照

| 验证项 | 修改前（Before，`0.996s`） | 修改后（After，`1.027s` / `-O` `1.019s`） | 根因与改法 |
|---|---|---|---|
| 01. 开源 Playwright stdio 配置（`oss_10`）审计 | PASS（`checked=1, WARN`） | PASS（`checked=1, WARN`） | 保持既有 `mcpServers` 检出 |
| 02. 开源 Playwright VS Code 配置（`oss_11`）审计 | PASS（`checked=1, WARN`） | PASS（`checked=1, WARN`） | 同上 |
| 03. VS Code JSONC `"servers"` + `0.0.68` + `--caps=all` 拦截 | **FAIL**（仅报 `MCP_CONFIG_INVALID_JSON`） | **PASS**（`rc=1`，精准命中 `LEGACY_INLINE_SNAPSHOT` + `CAPS_BLOAT`） | 新增引号感知 `_strip_jsonc` 并合并读取 `mcpServers` 与 `servers` |
| 04. Healer 注释掉 `expect(...)` 拦截 | **FAIL**（`rc=0`，0 告警漏放） | **PASS**（`rc=1`，命中 `HEALER_DELETED_ASSERTION`） | `audit_unified_diff` 按行剥离引号外 `//` / `/* */` 注释 |
| 05. 良性注释提 `test.skip()` / `waitForTimeout(3000)` 零误报 | **FAIL**（`rc=1, BLOCK`, 2 误报） | **PASS**（`rc=0, PASS`, 0 误报） | 同上，注释内容不再触发规则 |
| 06. 仅含注释 `expect()` 与 `pageerror` 的 `.spec.ts` 拦截 | **FAIL**（`rc=0`，0 告警漏放） | **PASS**（`rc=1`，命中 `SPEC_ZERO_ASSERTIONS` + `SPEC_MISSING_RUNTIME_ERROR_GUARD`） | `audit_spec_file` 跨行追踪并剥离 `/* */` 与 `//` 注释 |
| 07. 缺失输入文件 `--json` fail-closed | **FAIL**（`rc=2`，无 JSON 输出） | **PASS**（`rc=1`，合法 `BLOCK` JSON） | 统一输出结构化 `INPUT_FILE_NOT_FOUND` JSON 并返回 `1` |
| 08. 非对象 JSON 数组 `[1,2,3]` fail-closed | **FAIL**（抛出 `AttributeError` traceback） | **PASS**（`rc=1`，合法 `BLOCK` JSON） | 显式校验 `isinstance(data, dict)` |
| 09. 非法 `--budget --steps 0` fail-closed | **FAIL**（抛出 `ValueError` traceback） | **PASS**（`rc=1`，合法 `BLOCK` JSON） | CLI 捕获 `ValueError` 输出 JSON 并返回 `1` |
| 10. 内置 `--selftest`（含 `python -O`） | PASS（`14/14`） | PASS（`20/20`，常规与 `-O` 均通过） | 清除 `main()` 处 `assert`，按 `AGENTS.md:L55` 补齐 6 项回归用例 |

## 3. 适用边界与未验证项

- **适用**：高频启用 Playwright Test Agents Healer 时拦截 Diff/Spec 假绿改动（删减或注释断言、弱化断言、改预期值、静音运行时错误、新增 `skip`/`fixme`），以及审查 `.mcp.json` / `.vscode/mcp.json` 膨胀配置。
- **不适用**：未启用自动 Healer 或测试改动极小时直接人工审 `git diff -- tests/`；无法识别“保留全部断言但把业务动作从 Publish 误修为 Save draft”的语义歧义（仍须人工对照 `specs/`）。
- **未验证**：在线云端 LLM 实跑账单、真实生产 Web 应用 Healer 误修率、外部仓库采纳（当前 `0`）、独立盲审（当前 **未评**）。
