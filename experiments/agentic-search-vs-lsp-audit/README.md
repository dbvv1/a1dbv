# Agentic Search (`grep`) vs AST/LSP 检索对比与工具形态离线基准

纯 Python 3 标准库实现、零外部依赖的可重跑实验与跨语种符号引用解析脚本，对应研究核查记录 [`docs/research/2026-12-12-agentic-search-vs-rag-and-lsp-audit.md`](../../docs/research/2026-12-12-agentic-search-vs-rag-and-lsp-audit.md) 与三仓实测记录 [`docs/research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md`](../../docs/research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md)。

## 验证内容

1. **干净仓（`remeda` 区间）vs 高同名噪声仓（`hono` 区间）对照**：对比词法 `grep_inline` 与 Python `ast` 符号引用解析在“代码调用方定位”任务上的 Precision / Recall / F1 与估算 token 成本。
2. **工具返回形态（Output Shape）对照**：同一 AST 后端，对比裸 `file:line:col`（触发逐点 `read_file` 往返）与附带 `±2` 行内联源码的后续读文件次数与总 token 开销。
3. **真实仓库符号引用与 `semantic ⊂ textual` 重命名对照（`--ast-refs` / `--compare-rename`）**：解析真实 Python 包层级（含 `src/` 布局、`__init__.py` 相对导入、`module.Symbol` 属性/子类/装饰器引用、忽略未触达目标符号的旁观 `import`）及 Node.js ESM `.mjs`/`.js` 导出与命名/别名/命名空间导入，自动排除 `.git/`/`__pycache__/`、兼容 UTF-8 BOM 并拦截软链/NTFS 目录联接点越界（`PATH_ESCAPE` / `exit 2`）。
4. **可行动空结果契约（GNU `grep` + Claude Code `v2.1.208`）**：严格区分 `exit 0`（`MATCH`）、`exit 1`（合法 `NO_MATCH`）、`exit 2`（非法正则、缺失目录或 `PATH_ESCAPE` `ERROR`，绝不伪装成 `NO_MATCH`）与分页越界 `PAST_END`。

## 快速用法

```bash
# 运行 28 项确定性自测（兼容 python -O）并生成 results.json
python -O experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py \
  --selftest \
  --json-out experiments/agentic-search-vs-lsp-audit/results.json

# 仅输出干净仓 vs 噪声仓基准 JSON
python experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py --benchmark

# 以严格 0/1/2 退出码契约检索本地目录
python experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py \
  --search "compute_invoice_tax" \
  --root experiments/agentic-search-vs-lsp-audit

# 在真实仓库解析 Python 或 Node.js ESM 符号引用并对照明细重命名盲区
python experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py \
  --ast-refs --root . --module scripts.validate_task --symbol main
python experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py \
  --compare-rename --root . --module scripts.validate_task --symbol main
```

## 明确未验证边界

- 已在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与多语言仓 `oil-oil/oil-ui@6abfc51` 隔离工作树完成跨模块实做（**他仓采用 = 0**）；**在线多模型真实检索轨迹与真实 `pyright`/`tsserver` 大仓守护进程冷启动延迟**均标为 **「未验证」**。
