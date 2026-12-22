# AI Architecture Drift, Cycle & Clone Offline AST Gate

零依赖（纯 Python 3 标准库 `ast`）离线架构适应度门禁，用于拦截多轮 AI 迭代引入的跨层非法导入、循环依赖、改名逻辑克隆膨胀与单函数圈复杂度陡增。

对应研究核查记录：[`docs/research/2026-12-12-ai-arch-drift-and-clone-gate-audit.md`](../../docs/research/2026-12-12-ai-arch-drift-and-clone-gate-audit.md)。

## 检测规则

| 规则 ID | 严重级 | 拦截目标 |
| :--- | :--- | :--- |
| `ILLEGAL_LAYER_IMPORT` | HIGH | 违反 JSON 层级白名单的跨层导入（同时支持绝对与相对导入） |
| `CIRCULAR_DEPENDENCY` | HIGH | 基于 Tarjan 强连通分量（SCC）检测 2+ 模块环与自环 |
| `LOGIC_CLONE_BLOCK` | MEDIUM | 归一化绑定局部变量/形参（保留外部类名与调用）后的 AST 子树哈希，拦截非平凡逻辑复制粘贴克隆，豁免 `unittest` 生命周期夹具 |
| `CYCLOMATIC_COMPLEXITY_SPIKE` | HIGH | 新增函数超 `--max-complexity` 阈值，或 `scan-diff` 下遗留函数圈复杂度违反“只降不升”棘轮 |
| `SYMLINK_OR_JUNCTION_ESCAPE` | HIGH | 阻断越出扫描根的符号链接或 Windows NTFS 目录联接（Junction）逃逸 |

## 快速运行

```bash
# 1. 运行内置 28 项回归自测（兼容 python -O 与 UTF-8 BOM）
python experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py --selftest
python -O experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py --selftest

# 2. 运行合成健康分层仓 vs AI 腐蚀仓对比
python experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py demo-synthetic

# 3. 增量 PR / 工作树切片门禁（新增函数 CC<=15，遗留函数只降不升）
python experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py scan-diff --repo . --base HEAD --json

# 4. 扫描任意 Python 目录（可附 --policy layers.json 与 --max-complexity）
python experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py scan-repo scripts --max-complexity 25
```

## 适用边界

- 仅覆盖 Python 静态 AST 与模块导入图，不解析动态 `importlib.import_module` 反射调用。
- 跨语言企业微服务长期演进的架构腐蚀因果与组织级 CI 落地摩擦标为**「未验证」**。
