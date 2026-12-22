# Spec-Driven PBT 与不变量防假绿离线门禁

本实验对应核查文档 `docs/research/2026-12-12-spec-driven-pbt-and-invariants-audit.md`，使用**纯 Python 3 标准库**（零外部依赖、零网络调用、确定性随机种子）验证三个核心命题：

1. **防测试继承代码假设**：针对信用额度/配额状态机（`CreditLedger`）注入 4 类语义缺陷（切换套餐残留预占、部分扣款余额泄漏、单笔限额 `<` vs `<=` 越界、充值幂等重放），照着实现快乐路径写的 Code-Driven 单元测试全部 **假绿（PASS）**；
2. **Spec-Driven 状态机不变量 + 最小反例收缩**：仅凭产品规格不变量驱动的种子状态机 PBT 在干净实现上 100% 通过，并确定性捕获全部 4 类语义变异体，通过内置 delta-debugging 收缩器把随机操作序列压缩为 **2–3 步最小反例**；
3. **双轨互补性边界**：注入第 5 类畸形输入崩溃变异体（`None` / `"12abc"` / `NaN` / `bool`），验证仅生成合法领域操作的 Spec-Driven PBT 会漏检，而 Code-Driven 输入鲁棒性检查立即捕获——复现 `arXiv:2611.15920v1` 揭示的近 60% 缺陷互不重叠的互补关系。

## 快速复现

```bash
# 运行 32 项无 raw assert 确定性自测（兼容 python -O 与 --json）并输出结构化结果
python -B -O experiments/spec-driven-pbt-gate/check_spec_pbt_gate.py --selftest --json-out experiments/spec-driven-pbt-gate/results.json

# 查看 6 种实现模式（clean + 5 类变异体）的完整对比矩阵与最小收缩反例
python -B experiments/spec-driven-pbt-gate/check_spec_pbt_gate.py --run-demo --seed 20261212 --examples 120

# 对真实 Python 或 Node.js ESM / TypeScript（支持无后缀 .ts、index.ts 目录桶与工作区 @scope/pkg 导入，以及 stateful / function_properties 双模式）运行规格不变量探针
python -B experiments/spec-driven-pbt-gate/check_spec_pbt_gate.py --probe-spec spec.json --repo-root . --require-mutant-kill --examples 80 --json
```

## 退出码契约

- `0`：所有自测或演示矩阵按预期完成；
- `1`：自测断言失败或门禁未达预期；
- `2`：缺少必需参数或参数非法（例如无参数、`--seed -1`、`--examples` 越界）。
