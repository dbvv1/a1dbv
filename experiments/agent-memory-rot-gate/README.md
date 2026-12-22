# Agent Cross-Session Memory Rot, Truncation & Contradiction Gate

纯 Python 标准库（零第三方依赖）离线审计门禁，用于扫描编码 Agent 的 `MEMORY.md` 索引与主题记忆目录，防止静默截断、密钥泄漏、路径死链腐化与规则自相矛盾：

1. **`MEMORY_INDEX_LINE_TRUNCATION`（CRITICAL）**：`MEMORY.md` 超过 200 行上限（默认 `--max-lines 200`；超过 85% 即 170 行发出 `MEMORY_INDEX_NEAR_LIMIT` MEDIUM 预警），明确报告尾部将被静默截断的行数（按时间追加时即**最新规则最先丢失**）。
2. **`MEMORY_INDEX_BYTE_TRUNCATION`（CRITICAL）**：`MEMORY.md` 超过 25,600 字节（25KB，默认 `--max-bytes 25600`；超过 85% 发出 MEDIUM 预警）。
3. **`MEMORY_SECRET_LEAK`（CRITICAL）**：扫描 `MEMORY.md` 与所有主题 `.md` 文件中的疑似明文密钥/Token（`sk-ant-`、`sk-`、`ghp_`、`AKIA`、`xoxb-`、`AIza`、PEM 私钥、明文 `password=`），自动放行 `proxy-managed` 等占位符。
4. **`MEMORY_DEAD_TOPIC_LINK`（HIGH）**：检测 `MEMORY.md` 中指向不存在主题文件的相对 Markdown 链接。
5. **`MEMORY_STALE_WORKSPACE_PATH`（HIGH）**：结合 `--repo-root` 校验记忆文件中反引号引用的代码路径（如 `` `src/old_auth.py` ``），拦截指向已删除/重命名文件的死链腐化。
6. **`MEMORY_RULE_CONTRADICTION`（HIGH）**：检测记忆包内针对同一反引号主体词出现相反极性约束（如 `Always use` vs `Never use`、`始终使用` vs `禁止使用`），输出冲突行定位与修剪建议。

## 快速运行

```bash
# 运行 32 项内置自测（常规与 -O 模式一致）
python -B experiments/agent-memory-rot-gate/check_memory_rot_gate.py --selftest
python -B -O experiments/agent-memory-rot-gate/check_memory_rot_gate.py --selftest

# 审计记忆目录（或用 --agent-docs 仅审计仓库内 AGENTS.md/CLAUDE.md/MEMORY.md/.agents/.claude）
python -B experiments/agent-memory-rot-gate/check_memory_rot_gate.py \
  --memory-dir . \
  --agent-docs \
  --repo-root . \
  --format markdown
```

## 退出码约定

- `0`：通过（0 条 CRITICAL / HIGH 阻断项）
- `1`：阻断（存在至少 1 条 CRITICAL / HIGH 风险项，并附可操作修剪清单）
- `2`：参数缺失或目录不存在

## 适用边界与「未验证」声明

- 本门禁为**离线静态审计工具**，不调用外部模型或向量库；长周期多模型线上记忆准确率与向量库/Markdown 配对胜负标为**「未验证」**。
- 冲突检测聚焦显式极性指令与反引号主体词配对，不能替代大重构后的快速人工复核。
