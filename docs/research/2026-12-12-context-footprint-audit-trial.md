# 上下文固定税静态审计脚本（`docs/03-context-engineering.md` §4.7）双仓实测记录

**结论**：`docs/03-context-engineering.md` §4.7 原稿脚本在两个真实外部公开仓（`pallets/click` 与 `ai/nanoid`）的 5 项跨模块上下文场景下仅通过 **1/5**（仅空基线通过）：原稿虽在正文声称统计 `.mcp.json` 连接数却完全未读 `.mcp.json`，遇到 UTF-8 BOM `SKILL.md` 时静默漏算 53.7% Skill 描述面字节，漏计 `.claude/rules/` 常驻规则与嵌套 `CLAUDE.md`，误把 `.venv/` 内的依赖 `AGENTS.md` 算作项目嵌套指令，且对不存在目录静默返回退出码 `0`。修复并回写 `docs/03-context-engineering.md` §4.7 后，两仓均提升至 **5/5**，且正文提取版在常规与 `python -O` 模式下复检全绿。

## 1. 实测对象与环境

- **实际读者入口**：[`docs/03-context-engineering.md`](../03-context-engineering.md#47-静态审计工作区常驻上下文体积与跨压缩交接清单)（§4.7 `measure_context_footprint`）
- **外部公开测试仓（在临时隔离目录浅克隆，测毕清理）**：
  - Python 生态：[`pallets/click`](https://github.com/pallets/click) @ `656c391b60`
  - JavaScript 生态：[`ai/nanoid`](https://github.com/ai/nanoid) @ `ca08cb09b1`
- **运行环境与日期**：Windows 原生 Git + Python 3.13，核实日期 `2026-12-12`。

## 2. 修改前后双仓 5 场景实证对照

| 场景 | 验证目标 | 修改前 `pallets/click` | 修改前 `ai/nanoid` | 修改后 `pallets/click` | 修改后 `ai/nanoid` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **S1** | UTF-8 BOM + CRLF `SKILL.md` + `.claude/rules/`（常驻 vs `paths:` 作用域）+ `.mcp.json`（2 启用 / 1 禁用） | **FAIL**（`0.071s`）：BOM Skill 漏算（`44B` vs `95B`），漏 `.claude/rules/testing.md` 与 `.mcp.json`，估算偏低 `30` vs `54` | **FAIL**（`0.067s`）：同左（`44B`，漏 Rules 与 `.mcp.json`，估算 `30` vs `54`） | **PASS**（`0.073s`）：`skill_frontmatter=95B`、`testing.md=35B`、`scoped_rules=1`、`mcp_enabled=2`/`disabled=1` | **PASS**（`0.069s`）：同左，全部字段准确命中 |
| **S2** | 嵌套 `src/CLAUDE.md`（或 `bin/CLAUDE.md`）+ `tests/AGENTS.md` + `.venv/` & `node_modules/` 噪声 | **FAIL**（`0.078s`）：表面输出 `2`，实为误计 `.venv/.../AGENTS.md` 且漏计嵌套 `CLAUDE.md`（正负错互相掩盖） | **FAIL**（`0.069s`）：同左，误计 `.venv` 且漏计 `bin/CLAUDE.md` | **PASS**（`0.074s`）：剪枝 `.venv`/`node_modules`，准确列出 2 份真实嵌套指令 | **PASS**（`0.069s`）：剪枝噪声，准确列出 `bin/CLAUDE.md` 与 `tests/AGENTS.md` |
| **S3** | 畸形 `.mcp.json`（`{broken json`）容错 | **FAIL**（`0.100s`）：完全未读取 `.mcp.json`，零告警静默放行 | **FAIL**（`0.070s`）：同左 | **PASS**（`0.084s`）：不崩溃，输出 `warnings` 指向 `.mcp.json parse error` | **PASS**（`0.084s`）：同左 |
| **S4** | 缺失目录输入（`nonexistent_subdir_xyz`） | **FAIL**（`0.076s`）：静默输出全 0 JSON 且返回 `rc=0` | **FAIL**（`0.067s`）：同左 | **PASS**（`0.071s`）：`stderr` 报目录不存在，返回 `rc=2` | **PASS**（`0.071s`）：同左 |
| **S5** | 未修改上游仓零配置基线 | **PASS**（`0.083s`）：`rc=0`，全 0 输出 | **PASS**（`0.077s`）：`rc=0`，全 0 输出 | **PASS**（`0.079s`）：`rc=0`，全 0 且 `warnings=[]` | **PASS**（`0.071s`）：`rc=0`，全 0 且 `warnings=[]` |
| **总计** | 5 项跨模块真实任务场景 | **1/5** | **1/5** | **5/5** | **5/5** |

## 3. 适用边界与证据分级

- **证据分级**：
  - **外部公开仓实测**：已完成（`pallets/click` 与 `ai/nanoid` 双仓均 `1/5 -> 5/5`）。
  - **他仓采用**：**0**（尚未被外部项目实际接入日常 CI）。
  - **独立评审**：**未评（`UNREVIEWED`）**（本机独立盲评后端处于配额冷却中，保留待评材料）。
- **未验证与不适用边界**：
  - `.mcp.json` 静态审计仅统计配置中声明的启用/禁用服务器数量，**无法替代运行时 `tools/list` 的真实 JSON Schema Token 开销**；若单个 MCP 服务器暴露数十个长 schema 工具，实际启动开销会显著高于静态估算。
  - `bytes / 3.6` 仅为 ASCII/混合文本粗略量级估算，对纯中文/CJK 密集文档与具体模型分词器存在偏差。
  - 尚未在 macOS / Linux 符号链接目录树及 Claude Code / Codex 真实进程启动遥测中做端到端对比。
