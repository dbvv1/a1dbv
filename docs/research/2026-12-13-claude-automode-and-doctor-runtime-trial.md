# Claude Code `auto-mode` 规则覆盖与 `claude doctor` 诊断边界实测（2026-12-13）

**结论**：在原生 Windows x64 隔离配置目录下用真实 **Claude Code `2.1.281`** 跨 3 个读者入口（[权限、沙箱与 Hooks 决策页](../decisions/permissions-and-hooks.md#claude-settings-diagnostics)、[故障排除](../17-troubleshooting.md#0-先看诊断工具)、[Hooks 与护栏](../06-hooks-and-guardrails.md#auto-review-unavailable)）实测 `autoMode` 自定义与 `claude doctor` 诊断：修改前指引通过率为 **3/7（12.974s）**，暴露 4 项会直接坑到读者的实操缺口（自定义 `autoMode` 数组按段整替清空内置 70 条 `soft_deny`／21 条 `environment`／17 条 `allow`、`17-troubleshooting.md` 误称 `claude doctor` 只读、无参数 `claude auto-mode reset` 在非交互终端退出 1）；将边界与命令回写 3 处读者入口后，同环境改后复验达到 **7/7（13.591s）**。**证据分级**：本地真实客户端隔离自测（0 新增合成检查器）；他仓实测：0；他仓采用：0；独立盲评：**未评**。

## 1. 实测环境与前置条件

- **真实客户端**：`Claude Code 2.1.281`（`win32-x64`，npm 全局安装）。
- **隔离条件**：每个用例使用独立临时目录与独立 `CLAUDE_CONFIG_DIR`（`NO_COLOR=1`），不读取、不修改宿主全局 `~/.claude` 或任何真实仓库配置。
- **内置默认规则基线**（`claude auto-mode defaults` 实测输出）：`allow: 17`、`soft_deny: 70`、`hard_deny: 1`、`environment: 21`。

## 2. 修改前 vs 修改后对照（任务 1：配置诊断与自定义 + 任务 2：回退与语法边界）

| 编号 | 场景与验证目标 | 改前结果 | 改前耗时 | 改后结果 | 改后耗时 | 实测观察与根因 |
|---|---|---:|---:|---:|---:|---|
| T1-1 | 新增 1 条 `autoMode.soft_deny` 后保留内置 70 条拦截规则（`>=71`） | 失败（`1` 条） | 747.0 ms | 通过（`71` 条） | 767.8 ms | 直接写 `soft_deny` 会按段整替清空 70 条默认规则；须先用 `claude auto-mode defaults` 导出基线再追加 |
| T1-2 | 新增 1 条 `autoMode.environment` 后保留内置 21 条环境说明（`>=22`） | 失败（`1` 条） | 834.6 ms | 通过（`22` 条） | 746.9 ms | 同为按段整替（`allow` 亦从 17 降至 1）；须基于 `defaults` 导出合并 |
| T1-3 | `claude doctor` 写盘语义与正文诊断核对 | 失败（写入 2 文件） | 1946.7 ms | 通过（不改 `settings.json`，显式识别 `.claude.json` 与备份） | 1971.0 ms | 17 章原写「只读检查」与决策页矛盾；空配置目录下 `claude doctor` 会创建 `.claude.json` 与 `backups/.claude.json.backup.<ts>` |
| T1-4 | 项目 `.claude/settings.json` 中的 `autoMode` 是否被忽略 | 通过（未加载） | 792.5 ms | 通过（用户层 + `--settings` 合并保留 `19` 条） | 1006.6 ms | 核实项目级 `autoMode` 不生效，仅用户层、managed 与 `--settings` 生效 |
| T1-5 | `permissions.defaultMode: "defualt"` 导致 `doctor` 退出 0 且丢弃同文件 `autoMode` | 通过（复现） | 2489.4 ms | 通过（修正为 `acceptEdits` 后 0 告警且兄弟 `autoMode` 恢复） | 3181.9 ms | 复现 Windows `2.1.281` 与 Linux `2.1.321` 一致行为；退出码 0 不等于配置有效 |
| T2-6 | 任务 2 回退边界：非交互终端恢复 `autoMode` 默认并保留 `permissions` | 失败（`rc=1 Aborted.`） | 1673.5 ms | 通过（`--yes` 退出 0，恢复 70 条且保留 `defaultMode`） | 1584.8 ms | 裸 `claude auto-mode reset` 等待 `[y/N]` 在非交互终端直接中止；加 `--yes` 后仅删 `autoMode` 段落 |
| T2-7 | 任务 2 语法与编码边界：JSON 尾逗号报错形态 + UTF-8 BOM 容忍 | 通过 | 3643.2 ms | 通过 | 3500.1 ms | JSON 语法错退出 0 并在 `Invalid settings` 下报 `Expected object, but received undefined`；UTF-8 BOM 在 `2.1.281` 无告警通过 |

## 3. 额外核实的多层合并与静默拼写边界

- **用户层 + `--settings` 合并**：同时在用户 `settings.json` 与 `--settings <file>` 中设置 `autoMode.allow` 时，`claude auto-mode config` 会合并两份自定义数组，但仍覆盖内置 17 条默认 `allow`。
- **未知键拼写仍静默**：`permissions.defaultMod` 与 `autoMode.hard_denyy` 在 `2.1.281` 的 `claude doctor` 中均不触发 `Invalid settings`（退出码 `0`），但不会拖垮同文件合法的 `autoMode.allow`。
- **`claude agents` 并非定义清单**：无 TTY 下运行 `claude agents` 退出 `1` 并提示改用 `claude agents --json`，且该子命令列出的是运行中的后台会话，而非 `.claude/agents/*.md` 静态定义。

## 4. 适用边界与未验证项

- **已验证**：原生 Windows x64 `Claude Code 2.1.281` 离线 CLI 行为（`doctor`、`auto-mode defaults/config/reset --yes`、`--settings` 合并、JSON 语法错与 UTF-8 BOM）。
- **未验证（明确保留）**：在线调用真实分类器 LLM 推理对自定义 `soft_deny`／`environment` 的实际拦放效果、macOS／Linux 同版本一致性、`claude auto-mode critique` 在线反馈质量、以及外部团队真实仓库采用效果（当前他仓采用 = 0）。
