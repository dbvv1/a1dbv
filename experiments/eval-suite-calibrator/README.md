# 私有评估套件双向校准与防作弊门禁（`eval-suite-calibrator`）

> 对应文档：`docs/22-agent-evaluation.md`、`docs/research/2026-12-12-swe-bench-pro-v2-and-swe-sweep-eval-audit.md`、`docs/research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md`  
> 运行依赖：纯 Python 3 标准库 + 本地 `git`（零外部包、零联网请求）

## 解决什么问题

基于 SWE-Bench Pro V2（`arXiv:2610.24206v2`）与 SWE-sweep（`arXiv:2611.35250v1`），私有 Coding 评测集最常见的三类失真分别是：
1. **题目与验证器本身失效**：若不强制校验「空补丁必挂 + 参考补丁必过 + 实跑测试数 `> 0` 且 `skipped == 0`」，弱验证器会把未修代码的空补丁判成假绿。
2. **沙箱、控制面规则与构建钩子作弊**：即使断网，Agent 仍可能修改 `conftest.py` / `Makefile` / `.claude/` / `.codex/` / `AGENTS.md` / `SKILL.md` / 测试文件、注入 `{ skip: true }` 或 `process.exit(0)`、伪造 `go.mod` 本地 `replace` 或 `go.sum`，或在沙箱原地改缓存骗过原环境测试。
3. **指标口径误导**：`Pass@k`（至少蒙中 1 次）与 `Pass^k`（连续 `k` 次全过）在 `p=70%, k=3` 时相差 **63.00 个百分点**（`97.30%` vs `34.30%`）。

## 快速运行

```bash
# 1. 运行 32 项确定性自测（兼容 python -O 与单文档 --json 输出）+ 导出 Pass@k vs Pass^k 对照表
python -B -O experiments/eval-suite-calibrator/calibrate_eval_suite.py \
  --selftest \
  --run-matrix \
  --json-out experiments/eval-suite-calibrator/results.json

# 2. 对真实 Git 仓库运行双向校准并导出 docs/22 run_ab_eval.py 配对评测配置
python -B experiments/eval-suite-calibrator/calibrate_eval_suite.py \
  --calibrate-repo path/to/repo \
  --ref-patch path/to/reference.patch \
  --hidden-test path/to/hidden_test.py \
  --export-ab-spec path/to/ab_spec.json \
  --json

# 3. 支持 Node.js node --test 或 pytest 自定义验证命令的洁净工作树重评与 Git 提交区间审计
python -B experiments/eval-suite-calibrator/calibrate_eval_suite.py \
  --grade-repo path/to/repo \
  --candidate-patch path/to/candidate.patch \
  --test-cmd 'node --test path/to/hidden.test.mjs' \
  --json

python -B experiments/eval-suite-calibrator/calibrate_eval_suite.py \
  --repo path/to/repo \
  --audit-git-range BASE..HEAD \
  --json
```

## 28 项自测覆盖要点

- **01–12**：真实隔离 Git 仓库双向校准（空补丁假绿拦截、损坏参考补丁拦截）、洁净检出重评、`conftest.py` / `Makefile` / 测试文件 / `go.mod replace` / `go.sum` 拦截、原地沙箱篡改失效化、跳过测试假绿拦截与 `Pass@k` vs `Pass^k` 精确算术。
- **13–18**：删/改名测试文件、符号链接模式 `120000`、二进制补丁、`sitecustomize.py` 与引号转义路径、多行 `go.mod replace`、`.test.tsx` + `it.skip(`、`unittest expected failures` 拦截。
- **19–28**：UTF-8 BOM 补丁头与 AI 控制面钩子（`.claude/`、`.codex/`、`AGENTS.md`、任意层级 `SKILL.md`）拦截同时放行 `skills/*/scripts/*.mjs` 业务脚本、Node.js `{ skip: true }` / `process.exit(0)` 拦截、`node --test` 与 `pytest` 输出严格计数、`--test-cmd` 多语言校准重评、`--export-ab-spec` 桥接 `docs/22`、`--audit-git-range`、越界软链/NTFS 目录联接点 `PATH_ESCAPE`（退出码 `2`）与 CLI 错误码守卫。

## 适用边界与证据层级

- **他仓隔离工作树实做**：已在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与多语言仓 `oil-oil/oil-ui@6abfc51`（Node.js `node --test` + Python `unittest`）完成隔离工作树双向校准、洁净重评、5 类作弊向量拦截及未修改 `docs/22` `run_ab_eval.py` / `docs/07` `run_isolated_slice.sh` 串联验收（详见 [`docs/research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md`](../../docs/research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md)）。
- **本仓确定性自测**：`32/32` 双模式（标准与 `python -O`，`0` 条 `assert` 语句，含 Vitest／Jest `Tests` 行无双计校验与 `reference_tests_run` 精确透出）通过。
- **他仓采用与未验证边界**：**他仓采用 = `0`**，**独立盲评未评（`UNREVIEWED`）**；外部私有企业仓在 Docker/Firecracker 生产容器集群上的在线重评与实时性能基线回归仍标为**「未验证」**。
