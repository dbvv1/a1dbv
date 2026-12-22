# 跨端指令加载与 Harness 成本审计跨模块真实任务实测（2026-12-12）

**结论**：从实际读者入口 [`docs/03-context-engineering.md`](../03-context-engineering.md) 与 [`docs/decisions/instruction-files.md`](../decisions/instruction-files.md) 按指引运行 [`check_harness_and_loading.py`](../../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)，修改前在 10 项真实仓库与加载边界任务中仅 **2/10 通过**（`rglob("*")` 全量遍历 `.git`/`node_modules`、`.claude/CLAUDE.md` 的 `@../AGENTS.md` 与 `@./AGENTS.md` 无法解析、围栏代码块内 `@AGENTS.md` 误判为生效导入、纯空白/UTF-8 BOM `AGENTS.override.md` 漏报、忽略 `.codex/config.toml` `project_doc_max_bytes`、无 `--fail-on-error` CI 阻断）。修复并扩充 16 项无 `assert` 回归自测后，常规与 `python -O` 均达 **10/10 通过**，1,000 文件 `node_modules` 剪枝耗时由 **0.0251s 降至 0.0005s（50× 提速）**，`a1dbv-core` 审计耗时由 **0.2948s 降至 0.1652s**。

**验证范围与诚实边界**：本记录为本地确定性文件系统契约与真实目录结构（`a1dbv-core` 与 `templates/generic`）离线前后对照；**未调用** Claude Code / Codex / Cursor 闭源 CLI 在线模型，**他仓外部采用目前为 0**，**独立盲评当前为未评（UNREVIEWED）**。

## 1. 实际读者入口与实测任务

- **实际读者入口**：[`docs/03-context-engineering.md`](../03-context-engineering.md)（§2.1 与 §2.3）、[`docs/decisions/instruction-files.md`](../decisions/instruction-files.md)（Codex/Claude 加载排错）、[`experiments/harness-tax-and-loading-audit/README.md`](../../experiments/harness-tax-and-loading-audit/README.md)。
- **主任务（`a1dbv-core` 真实目录 + 跨端加载边界）**：实跑 `--audit-repo .`，同时构造大 `node_modules`、`.claude/CLAUDE.md` 相对 `@../AGENTS.md`、`@./AGENTS.md`、围栏代码块 `@AGENTS.md` 示例、UTF-8 BOM/纯空白 `AGENTS.override.md`、`.codex/config.toml` 64 KiB 预算及 `--fail-on-error` 阻断场景。
- **第二个真实任务（独立模板目录边界验证）**：对仓内 [`templates/generic`](../../templates/generic) 执行 `--audit-repo templates/generic --fail-on-error`，确认标准模板仓在严格 CI 模式下 `rc=0`、0 加载错误（发现 `AGENTS.md` 与 `CLAUDE.md` 共 2 个指令文件）。

## 2. 修改前后对照结果

| 任务编号 | 实测场景 | 修改前（2/10） | 修改后（10/10，常规 & `-O`） | 根因与改法 |
|---|---|---|---|---|
| T1 | `a1dbv-core` `--audit-repo .` 与 `.claude` 目录归属 | PASS（`0.2948s`） | PASS（`0.1652s`，11 文件） | `os.walk` 剪枝 + `_effective_audit_dir` 映射 `.claude` 回宿主目录 |
| T2 | 含 1,000 个文件的 `node_modules` 扫描 | FAIL（`rglob("*")` 全扫，`0.0251s`） | PASS（`os.walk` 就地剪枝，`0.0005s`） | 替换 `rglob("*")` 为 `os.walk` 剪枝 `SKIP_DIRS` |
| T3 | `.claude/CLAUDE.md` 导入 `@../AGENTS.md` | FAIL（`errors=1`，路径截断） | PASS（`errors=0`，精确还原 `.claude/CLAUDE.md`） | 支持 `@../AGENTS.md` 相对解析 + 函数入口统一 `.resolve()` |
| T4 | `CLAUDE.md` 围栏代码块内 `@AGENTS.md` 示例 | FAIL（误判为已生效导入） | PASS（忽略代码块，正确报抑制错误） | `extract_at_imports` 追踪 ```` ``` ```` / `~~~` 围栏状态 |
| T5 | 纯空白/UTF-8 BOM `AGENTS.override.md` | FAIL（`st_size > 0` 漏报） | PASS（准确报静默遮蔽错误） | 读取 `utf-8-sig` 并判 `strip() == ""` |
| T6 | `.codex/config.toml` 配置 `project_doc_max_bytes = 65536` | FAIL（硬编码 32 KiB 误报截断） | PASS（解析 `65536 B`，`truncated=False`） | 用标准库 `tomllib` 解析 `.codex/config.toml` 并支持 `--max-bytes` |
| T7 | 损坏仓执行 `--fail-on-error` CI 门禁 | FAIL（参数不存在，退出 `2`） | PASS（准确返回退出码 `1`） | 新增 `--fail-on-error` 并在 stdout 汇总 `errors` |
| T8 | 第二真实目标 `templates/generic --fail-on-error` | FAIL（参数不存在，退出 `2`） | PASS（`rc=0`，`errors=0`，2 文件） | 验证干净模板仓严格门禁通过 |
| T9 | `CLAUDE.md` 使用 `@./AGENTS.md` | FAIL（未识别，误报抑制） | PASS（`errors=0`，正确加载） | 正则支持 `@./AGENTS.md` 与多层 `@../AGENTS.md` |
| T10 | `--selftest`（常规 & `python -O`，零 `assert`） | PASS（`9/9`） | PASS（`16/16`，零 `assert`） | 补齐 7 条真实失败回归用例 |

## 3. 适用边界与未验证项

- **适用**：多 Agent（Codex + Claude Code）共用仓库或 CI 流水线中，离线核查 `AGENTS.md` / `CLAUDE.md` 发现链、预算截断、空覆盖遮蔽、围栏示例误判与 HarnessTax 二次方成本敏感度。
- **不适用 / 未验证**：
  - 不模拟用户级 `~/.codex/config.toml`、托管企业策略或 Claude Code 交互式外部导入弹窗批准状态；
  - 仅核对文件系统加载契约，不代表模型实际遵守规则；闭源 CLI 在线加载行为仍为**未验证**，外部采用为 **0**，独立盲评为**未评（UNREVIEWED）**。
