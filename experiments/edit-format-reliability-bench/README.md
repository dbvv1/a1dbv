# 编码 Agent 四种编辑接口可靠性与静默错改离线基准

本实验对应核查文档 [`docs/research/2026-12-12-edit-format-hashline-vs-patch-audit.md`](../../docs/research/2026-12-12-edit-format-hashline-vs-patch-audit.md) 与三仓实测记录 [`docs/research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md`](../../docs/research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md)，使用**纯 Python 3 标准库**（零外部依赖、零网络调用）确定性对比 4 种编辑接口（`unified_diff`、`str_replace`、`line_number_patch`、`hashline_anchor`），并提供真实文件级分配式锚点 CLI（`serve` / `apply-hashline` / `apply-str-replace` / `--replay-repo`）：

- **A. 干净单处修改**：验证四种接口基线均能正确落盘；
- **B. 并发上游行号偏移（含空行哈希碰撞防护）**：实证 `line_number_patch` 静默覆写错误语句，而绑定 `±3` 邻域去尾空白上下文与总行数的 `hashline_anchor` 即使在连续空行移位（如 `bottle.py` 头部 docstring 空行）下仍写前拒改返回 `E_STALE_ANCHOR` 与最新锚点；
- **C. 重复字节一致样板代码**：实证首命中 `str_replace` 静默改错第一个处理器、严格 `str_replace --strict` 报 `E_AMBIGUOUS_MATCH`，而分配式 `hashline_anchor`（如 `Python-Markdown` `blockprocessors.py` 连续 8 处同字节 `block = blocks.pop(0)`）精准命中第 $k$ 个副本；
- **D. 空白/缩进漂移与 BOM/CRLF 保真**：实证 `hashline_anchor` 凭锚点与去尾空白邻域校验一次成功，且对真实文件原样保留 UTF-8 BOM 与 CRLF/LF 行尾；
- **E. 同轮多 Hunk 原子批处理与关联 `git worktree` 会话兼容**：实证 `hashline_anchor` 支持有状态 `--session`（自动穿透关联 `git worktree` 的 `.git` 指针文件）与无状态 `<5char>.<8hex>` 令牌，区间重叠时原子回滚报 `E_BATCH_OVERLAP`，`--repo-root` 阻断软链/NTFS 目录联接点越界（`E_PATH_ESCAPE`）；
- **F. 短密集文件读侧 Token 税反例**：量化每行锚点前缀带来的读侧 token 增量，明确小文件整改或原生 `apply_patch` 模型的适用边界。

## 快速复现

```bash
# 运行 32 项确定性自测（兼容 python -O）并输出结构化结果
python -O experiments/edit-format-reliability-bench/bench_edit_formats.py --selftest --json-out experiments/edit-format-reliability-bench/results.json

# 打印完整 6 场景对比矩阵或在真实代码库（含 .svelte/.vue/.mts/.cts）运行无损多文件重放
python experiments/edit-format-reliability-bench/bench_edit_formats.py --run-bench
python experiments/edit-format-reliability-bench/bench_edit_formats.py --json replay-repo .

# 真实文件切片锚点分发与无状态/会话式原子写回
python experiments/edit-format-reliability-bench/bench_edit_formats.py serve path/to/file.py --start-line 1 --end-line 40 --json
python experiments/edit-format-reliability-bench/bench_edit_formats.py apply-hashline path/to/file.py --edits-json '[{"from":"<anc>.<cs8>","to":"<anc>.<cs8>","lines":["new line"]}]' --repo-root . --json
```

## 退出码契约与未验证边界

- `0`：自测、基准矩阵、无损仓库重放或文件编辑按预期完成；`1`：陈旧锚点 `E_STALE_ANCHOR`、区间重叠 `E_BATCH_OVERLAP`、歧义匹配 `E_AMBIGUOUS_MATCH` 或缺失文件；`2`：参数非法、跨文件会话错绑 `E_SESSION_FILE_MISMATCH` 或软链/NTFS 联接点越界 `E_PATH_ESCAPE`。
- 已在 `svelte@10fdca7`、`xyflow@a50bf03`（含 `.svelte` 组件）、`floating-ui@c3042f1`（含 `.vue` 组件）、`bottle@4bf4816`、`Python-Markdown@748c156` 与 `oil-ui@6abfc51` 隔离工作树完成实做（见 [`docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md`](../../docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)，**他仓采用 = 0**）；**在线多模型真实编辑成功率与总账单对比**标为 **「未验证」**。
