# AI Test Tautology Auditor & Mini Mutation Testing Gate

零第三方依赖（纯 Python 3 标准库 + JS/TS 可选调用本机 Node.js `v22.6+`）离线门禁，用于拦截 AI 生成单元测试的「高行覆盖率 + 零缺陷拦截」幻觉：

1. **静态测试坏味审计（`audit-tests` 文件/目录、`audit-diff`、`audit-git`）**：同时支持 Python AST 与 JS/TS（`node:test` / Vitest / Jest）词法括号平衡解析（保留字符串内 `https://`、跨行/嵌套 `expect(fn()).to*()`、`.runIf().each()` 柯里化修饰、同文件辅助断言委托，以及裸回调 spy 与依赖 stub 分离），检测 `NO_ASSERTIONS`、`TAUTOLOGICAL_ASSERT`、`WEAK_ASSERTION`、`OVER_MOCKING` 与 `ASSERTION_LAUNDERING` 五类坏味；目录扫描对 `0` 测试文件（`NO_TEST_FILES_SCANNED`）与符号链接/NTFS 联接点越界（`SYMLINK_OR_JUNCTION_ESCAPE`）严格 `fail-closed`（退出码 `2`）。
2. **真实开源语料重放（`replay-oss`）**：复验 15 份 Python 开源测试文件校准（FPR `2.59% -> 0.87%`、空心 AI 负样本 TPR `10/10`、`psf/requests/structures.py` 变异对照 `46.67%` vs `93.33%`），并在 `svelte@10fdca7`、`xyflow@a50bf03`、`floating-ui@c3042f1`（`67` 文件 `563` 用例误报 `445 -> 0`，仅余 `9` 例真实无断言历史烟雾/TODO 用例）完成跨仓验证。
3. **隔离变异测试引擎（`mutate-files`，支持 Python 与 Node/TS）**：Python 基于 `sys.settrace` + AST 单点变异；JS/TS 在只读临时沙箱副本中通过 `node [--experimental-strip-types] --test` 并行评估算术、比较、布尔与返回值单点变异杀伤率（不触碰原工作树文件）。

## 快速运行

```bash
# 1. 运行内置确定性自测（常规与 python -O 均完整执行 32 项检查，0 assert）
python experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py --selftest
python -O experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py --selftest

# 2. 对 PR Git 范围或测试文件/目录运行静态测试坏味门禁
python experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py audit-git origin/main..HEAD --repo-root . --fail-on-smells
python experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py audit-tests packages/utils/test --fail-on-smells

# 3. 对 Python 或 JS/TS 核心模块运行隔离变异测试门禁
python experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py mutate-files --source src/clamp.ts --test test/clamp.test.ts --min-score 80
```

## 边界说明

- **PR Diff 作用域优先**：成熟开源仓存量测试中普遍含少量「不抛异常/不死递归即通过」的历史烟雾用例，阻断门禁应绑定 `audit-git` / `audit-diff` 新增或改写测试。
- **变异引擎边界**：内置轻量引擎不自动剔除复杂等价变异体，JS/TS 变异运行器面向 `node:test` 纯逻辑/同目录模块；依赖打包别名或 JSDOM 的大型套件请用 `mutmut`（Python）、`Stryker`（JS/TS）或 `PIT`（Java）。详见 [`docs/research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md`](../../docs/research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md)（他仓采用 = `0`，独立盲评未评）。
