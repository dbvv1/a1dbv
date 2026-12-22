# `05-skills-and-plugins.md` Agent Skills 离线预检脚本跨仓实测

> **结论**：原样提取 [docs/05-skills-and-plugins.md](../05-skills-and-plugins.md)（L70–134）的离线 Skill 预检脚本，在原生 Windows（Python `3.13.5`）跨 **`pallets/click`**（`.claude/skills/`）与 **`ai/nanoid`**（`.agents/skills/`）两座外部公开仓实测 5 类真实场景，旧版在两仓均 **`0/5`**——因 L104 引号未转义与 L120–121 正则内嵌裸换行，脚本在编译阶段即抛出 **`SyntaxError: unterminated string literal`**（`rc=1`），完全无法运行；且即便手修语法，仍会在 CRLF/UTF-8 BOM、多行 YAML `description: >`、`#anchor` 链接、代码块内示例链接、单 Skill 目录直传、越界链接 `../../../README.md` 与缺失路径参数上失效。
> **修复**：已将完整可编译且修复全部 6 类边界的零依赖实现写回 `docs/05-skills-and-plugins.md`，两仓 5 场景复验均 **`5/5`** 通过（单次耗时 `0.07–0.08s`）。
> **验证口径**：本记录属于**外部公开仓隔离副本实测**（零新增合成检查器）；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 环境与受测对象

- **日期与环境**：2026-12-12，原生 Windows，Git `2.56.0.windows.1`，Python `3.13.5`。
- **实际读者入口**：[docs/05-skills-and-plugins.md](../05-skills-and-plugins.md)（`离线预检：在入库前拦截超限 Frontmatter、断链与不可移植字段`）。
- **两座跨生态外部公开仓**（独立浅克隆至系统临时目录，测完即清，零污染本仓）：
  1. **主仓（Python）**：`pallets/click`（基线 `656c391b60`，测试 `.claude/skills/click-cli-helper/`）。
  2. **边界仓（JavaScript / Node）**：`ai/nanoid`（基线 `ca08cb09b1`，测试 `.agents/skills/nanoid-id-audit/`）。

## 2. 修改前 vs 修改后 5 场景实测对照

| 场景 | 预期行为 | `pallets/click` 修改前 | `pallets/click` 修改后 | `ai/nanoid` 修改前 | `ai/nanoid` 修改后 |
|---|---|---|---|---|---|
| **S1 CRLF + UTF-8 BOM + 多行 `description: >` + `#usage` 锚点 + 代码块示例链接** | `rc=0`，`errors=[]` | **`SyntaxError`** `rc=1`（`0.071s`） | **`rc=0`**，`errors=[]`（`0.078s`） | **`SyntaxError`** `rc=1`（`0.064s`） | **`rc=0`**，`errors=[]`（`0.067s`） |
| **S2 直接传入单个 Skill 目录参数** | `rc=0`，输出 1 条报告 | **`SyntaxError`** `rc=1`（`0.074s`） | **`rc=0`**，`count=1`（`0.079s`） | **`SyntaxError`** `rc=1`（`0.070s`） | **`rc=0`**，`count=1`（`0.079s`） |
| **S3 越界资源链接**（`../../../README.md`） | `rc=1`，报越界错误 | **`SyntaxError`** `rc=1`（`0.072s`） | 拦截 **`rc=1`**（`0.070s`） | **`SyntaxError`** `rc=1`（`0.071s`） | 拦截 **`rc=1`**（`0.074s`） |
| **S4 显式传入不存在路径**（`nonexistent/skills`） | `rc=1`，报 `path not found` | **`SyntaxError`** `rc=1`（`0.071s`） | 拦截 **`rc=1`**（`0.072s`） | **`SyntaxError`** `rc=1`（`0.070s`） | 拦截 **`rc=1`**（`0.073s`） |
| **S5 宿主专有字段与 `!` 动态注入提示** | `rc=0`，输出 2 条 `portability_notes` | **`SyntaxError`** `rc=1`（`0.067s`） | **`rc=0`**，`notes=2`（`0.082s`） | **`SyntaxError`** `rc=1`（`0.069s`） | **`rc=0`**，`notes=2`（`0.074s`） |

## 3. 适用边界与未验证项

- **适用范围**：适合无 PyYAML 依赖的 CI 预检与跨客户端 Skill 目录审查；零依赖 frontmatter 解析仅覆盖单行键值与基础块标量（`>`/`|`），不校验复杂嵌套 YAML 对象（如 `hooks` 内部字段合法性）。
- **安全边界**：静态预检仅提示 `allowed-tools` / `hooks` / `!` 等宿主专有特性，不能替代在目标客户端（Claude Code / Codex / Gemini CLI）中实测权限拦截是否生效。
- **未验证项**：未在真实多客户端 Skill 加载器中端到端对照运行；未在 macOS/Linux 上复跑新版脚本；独立盲评后端额度冷却中（**未评**）；**他仓采用 = 0**。
