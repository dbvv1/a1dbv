# 跨端 `AGENTS.md` 加载边界与 Harness Tax 成本敏感度核查

本实验提供一份纯 Python 3 标准库、零网络依赖的可重跑脚本 [`check_harness_and_loading.py`](check_harness_and_loading.py)，用于：

1. **验证跨客户端指令加载契约（32 项无 `assert` 确定性回归用例 + Monorepo 子包链与大仓剪枝实查）**：
   - **Codex CLI**：自动读取根 `.codex/config.toml` 的 `project_doc_max_bytes`（未配置时默认 32 KiB，亦可用 `--max-bytes` 覆盖）检测根到 `--cwd` 子包链累计截断；拦截 0 字节及纯空白/UTF-8 BOM `AGENTS.override.md` 静默遮蔽同目录 `AGENTS.md`；提示 `0.169.0+` 未信任 CI 目录缺少 `--trust` 风险。
   - **Claude Code**：默认 `claude-md-or-agents-md` 下祖先目录 `CLAUDE.md` / `.claude/CLAUDE.md` / `CLAUDE.local.md` 抑制原生 `AGENTS.md` 回退；支持 `@AGENTS.md`、`@./AGENTS.md` 及 `.claude/CLAUDE.md` 的 `@../AGENTS.md` 多跳相对导入，同时**忽略围栏代码块内的示例文本**；检测紧跟标签缺空行（#110857）与双文件漂移风险。
   - **Monorepo 子包链、链接工作树与 CI 门禁**：传入子包目录或 `--cwd <subpkg>` 时自动上溯 `.git` 目录或链接 `git worktree` `.git` 指针文件还原根到子包真实加载链；就地剪枝 `.git`/`node_modules`/`.venv`/`.svelte-kit`/`dist`/`build`/`.turbo`/`.next`/`coverage`；越界符号链接/NTFS 联接 fail-closed 返回 `rc=2`（`PATH_ESCAPE`）；支持 `--json` 纯 JSON 标准输出与 `--fail-on-error`。
2. **复算前缀、二次方上下文与子 Agent 成本敏感度**：按 HarnessTax（`arXiv:2612.05657v1`）附录 C.3 公式 $T_{\text{input}}(n, p, h) = n p + h \frac{n(n-1)}{2}$，结合目标仓库真实 `AGENTS.md` token 预算，比较短（10 轮）、中（30 轮）、长（80 轮）调用下精简 4 工具与 23 工具／输出截断／3× 子 Agent 的累计输入倍率。

## 重跑命令

在仓库根目录执行：

```bash
python experiments/harness-tax-and-loading-audit/check_harness_and_loading.py \
  --selftest \
  --audit-repo . \
  --json-out experiments/harness-tax-and-loading-audit/results.json

# 作为 CI 阻断门禁（如校验独立模板或业务仓，有加载错误即返回退出码 1）
python experiments/harness-tax-and-loading-audit/check_harness_and_loading.py \
  --audit-repo templates/generic \
  --fail-on-error
```

## 适用边界与「未验证」说明

- **已验证**：上述 16 项跨端加载契约边界回归测试（常规与 `python -O`）、本仓与 `templates/generic` 实查及二次方成本敏感度计算，实测对照见 [`docs/research/2026-12-12-harness-loading-audit-chain-trial.md`](../../docs/research/2026-12-12-harness-loading-audit-chain-trial.md)。
- **未验证**：本脚本不调用闭源 CLI（Claude Code、Codex CLI、Cursor CLI）执行在线模型请求；真实闭源客户端的运行时加载行为、他仓外部采用（当前为 0）及独立盲评（当前为未评）均标为**「未验证 / 未评」**。
- 完整一手文献核查记录见 [`docs/research/2026-12-12-harness-tax-and-effort-audit.md`](../../docs/research/2026-12-12-harness-tax-and-effort-audit.md)。
