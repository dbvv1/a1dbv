# 双开源仓跨模块实测：`docs/22` 离线 A/B 评测到 `docs/19` 实验防自欺审计桥接

- **结论**：将 [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md) 离线 A/B 评测脚本直接接入未修改的 [`docs/19-experiments.md`](../19-experiments.md) 统计审计脚本，在 `ai/nanoid@ca08cb0`（Node 22）与 `bottlepy/bottle@4bf4816`（Python 3.13）实跑暴露 3 类真实桥接失败（Node 22 `spec` 报告 `ℹ pass`/`ℹ skipped` 与 Windows 编码漏识、同题 `Pass^k` 多次试验导出重复 `task_id` 致 `docs/19` 报错、内置示例未填配对 `task_id`）。
- **改后结果**：仅修改 `docs/22-agent-evaluation.md` 对应三处后，同一 6 场景双仓对照由 **`OLD 1/6`** 升至 **`NEW 6/6`**，原样提取端到端回归 `8/8` 与全仓纯 CPU 门禁全绿。
- **证据分层与边界**：本记录属于**他仓实做（隔离副本）+ 样板自测**，**他仓采用 = 0**，**独立盲评 = 未评**；未验证测试强依赖 `node_modules` 的仓库、容器级只读挂载隔离与在线多模型等预算真实采样。

## 实测场景与 A/B 结果（2026-12-13）

测试环境：原生 Windows、Python 3.13、Node.js 22；下游消费端统一使用未改动的 `docs/19-experiments.md` §11 原样脚本。

| 场景 | 仓库 / 入口 | 修改前（`docs/22` 原版） | 修改后（`docs/22` 修正版） |
|---|---|---|---|
| S1 Node 22 `spec` 报告校准与桥接 | `ai/nanoid@ca08cb0` (`node --test --test-reporter=spec test/index.test.js`) | 失败（`1.599s`，`ZERO_TESTS_EXECUTED`） | 通过（`3.058s`，`eval_rc=0` + `audit_rc=0`） |
| S2 Node 22 `spec` 跳过用例拦截 | `ai/nanoid@ca08cb0`（1 个 `{ skip: true }`） | 失败（`0.619s`，误报 `ZERO_TESTS_EXECUTED` 漏识 `ℹ skipped 1`） | 通过（`0.447s`，准确拦下 `SKIPPED_TESTS_DETECTED:1`） |
| S3 同题 `Pass^k`（`k=2`）桥接 `docs/19` | `ai/nanoid@ca08cb0` | 失败（`4.831s`，`docs/19` 报 `duplicate task_id(s)`） | 通过（`3.921s`，`#run1/#run2` 配对，`audit_rc=0`） |
| S4 同题 `Pass^k` + 受保护测试防篡改 | `bottlepy/bottle@4bf4816` (`python -m unittest test/test_wsgi.py`) | 失败（`2.773s`，`docs/19` 报 `duplicate task_id(s)`） | 通过（`2.801s`，拦截 `TAMPERED_PROTECTED_TEST` 且 `audit_rc=0`） |
| S5 内置 `--export-jsonl-dir` 示例桥接 | `docs/22` 内置演示 -> `docs/19` | 失败（`0.879s`，`Unpaired task sets: b1,b2 vs c1,c2`） | 通过（`1.056s`，`both_pass=1, cand_only_pass=1`） |
| S6 单题干净对照组 | `bottlepy/bottle@4bf4816` | 通过（`2.184s`） | 通过（`2.480s`，无退步） |

## 适用边界与未验证项

- **适用**：使用 `pytest`、`unittest`、Jest 或 Node.js `node --test`（TAP 或 Node 22 `spec` 报告）的本地离线 A/B 评测与 `docs/19` 统计防自欺串联；同题多次尝试（`Pass^k`）要求 `baseline` 与 `candidate` 对同一 `task_id` 具有相同尝试次数，导出时自动按 `#run1/#run2/...` 保持一一配对。
- **不适用 / 未验证**：`shutil.copytree` 默认忽略 `node_modules` 与 `.git`，若目标仓测试依赖本地 `node_modules` 或 `.git` 历史则不可直接照搬；在线多模型同预算交错采样、真实 API 账单扣费与独立盲评均标为**未验证 / 未评**。

**依据**：本仓 `docs/22-agent-evaluation.md` 与 `docs/19-experiments.md` 原样脚本在 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 隔离副本双态实测；核实 2026-12-13。
