# 离线配置排障脚本（`docs/17-troubleshooting.md`）双仓实测记录

**结论**：`docs/17-troubleshooting.md` 原稿一键离线排障脚本在两个真实外部公开仓（`pallets/click` 与 `ai/nanoid`）的 6 项常见配置故障场景下仅通过 **1/6**：原稿把 `CLAUDE.md`/`GEMINI.md` 混入 Codex 32 KiB 预算并对代码块里的 `@docs/example.md` 误报断链，遇到 UTF-8 BOM 超 64 KB `SKILL.md` frontmatter 时漏报，遇到带尾逗号的畸形 `.claude/settings.json` 直接抛 `JSONDecodeError` 崩溃，漏检无界 `Bash(*)` 权限，且对不存在目录静默返回 `rc=0`。修复并回写 `docs/17-troubleshooting.md` 后，两仓均提升至 **6/6**，且从正文实抽脚本在常规与 `python -O` 模式下复检全绿。

## 1. 实测对象与环境

- **实际读者入口**：[`docs/17-troubleshooting.md`](../17-troubleshooting.md)（“一键离线排障”代码块）
- **外部公开测试仓（临时隔离目录浅克隆，测毕清理）**：
  - Python 生态：[`pallets/click`](https://github.com/pallets/click) @ `656c391b60`
  - JavaScript 生态：[`ai/nanoid`](https://github.com/ai/nanoid) @ `ca08cb09b1`
- **运行环境与日期**：Windows 原生 Git + Python 3.13，核实日期 `2026-12-12`。

## 2. 修改前后双仓 6 场景实证对照

| 场景 | 故障 / 边界条件 | 修改前 `pallets/click` | 修改前 `ai/nanoid` | 修改后 `pallets/click` | 修改后 `ai/nanoid` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **S1** | 18 KB `AGENTS.md`（含围栏示例 `@docs/nonexistent-example.md`）+ 18 KB `CLAUDE.md`（含真实断链 `@docs/missing-real.md`） | **FAIL 误报**（`0.080s`）：误报围栏示例断链，且把 37,593 B 混算进 Codex 32 KiB 预算误报截断 | **FAIL 误报**（`0.069s`）：同左 | **PASS**（`0.064s`）：`codex_bytes=18798` 零误报，仅精准报 `CLAUDE.md` 真实断链 | **PASS**（`0.065s`）：同左 |
| **S2** | UTF-8 BOM + CRLF 超 64 KB `SKILL.md` frontmatter | **FAIL 漏报**（`0.080s`）：`rc=0`, `warnings=[]` | **FAIL 漏报**（`0.075s`）：同左 | **PASS**（`0.073s`）：`rc=1`, 检出 `frontmatter > 64 KB` | **PASS**（`0.071s`）：同左 |
| **S3** | 畸形 `.claude/settings.json`（数组尾逗号） | **FAIL 崩溃**（`0.094s`）：抛 `JSONDecodeError` 堆栈，无结构化报告 | **FAIL 崩溃**（`0.082s`）：同左 | **PASS**（`0.073s`）：`rc=1`, `warnings` 明确报 `invalid JSON` | **PASS**（`0.065s`）：同左 |
| **S4** | 危险权限规则 `Bash(git * main)` + 无界 `Bash(*)` | **FAIL 漏报**（`0.081s`）：漏检 `Bash(*)` | **FAIL 漏报**（`0.074s`）：同左 | **PASS**（`0.069s`）：`rc=1`, 同时检出两条高危规则 | **PASS**（`0.067s`）：同左 |
| **S5** | 缺失工作区目录（`no_such_dir`） | **FAIL**（`0.070s`）：静默输出空告警且 `rc=0` | **FAIL**（`0.062s`）：同左 | **PASS**（`0.072s`）：`stderr` 报错并返回 `rc=2` | **PASS**（`0.066s`）：同左 |
| **S6** | 未修改上游仓干净基线 | **PASS**（`0.075s`）：`rc=0`, `warnings=[]` | **PASS**（`0.076s`）：`rc=0`, `warnings=[]` | **PASS**（`0.074s`）：`rc=0`, `warnings=[]` | **PASS**（`0.070s`）：`rc=0`, `warnings=[]` |
| **总计** | 6 项跨模块排障场景 | **1/6** | **1/6** | **6/6** | **6/6** |

## 3. 适用边界与证据分级

- **证据分级**：
  - **外部公开仓实测**：已完成（`pallets/click` 与 `ai/nanoid` 双仓均 `1/6 -> 6/6`）；未新增合成检查器脚本。
  - **他仓采用**：**0**。
  - **独立评审**：**未评（`UNREVIEWED`）**（本地盲评后端处于配额冷却中，保留待评材料）。
- **未验证与不适用边界**：
  - 脚本仅做静态文件与 JSON 语法/正则检查，无法替代各客户端运行时命令（如 `claude doctor` / `--safe-mode`）对宿主级托管策略（managed policy）、环境变量或动态 Hook 执行链的真实诊断。
  - 尚未在 macOS / Linux 符号链接配置目录及多层嵌套子目录 `@import` 相对路径上做实机复核。
