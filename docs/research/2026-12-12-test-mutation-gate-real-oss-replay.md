# R38 AI 单测坏味与变异门禁的真实开源测试集误报率实测与规则纠偏（2026-12-12）

> **结论 1**：在 3 个主流 Python 开源项目（`pallets/click`、`encode/httpx`、`psf/requests`）共 **15 个真实生产测试文件、693 个 pytest 可收集 `test_*` 函数**上重放 R38 原始规则，静态坏味误报率为 **18/694（2.59%）**；识别 5 类真实根因并纠偏后，误报率降至 **6/693（0.87%，相对下降 66.7%）**，其中 **14/15 个文件达到 0.00% 误报**，且 10 例空心 AI 单测负样本检出率（TPR）由 **9/10（90.0%）** 提升至 **10/10（100.0%，补齐 `AsyncMock` 拦截）**。
> **结论 2**：残留的 6 例告警全部位于 `psf/requests/tests/test_requests.py`，均属真实遗留的「不抛异常即通过」烟雾测试（`NO_ASSERTIONS`），这证明静态坏味门禁**严禁对遗留测试仓全量阻断，必须限定在 PR Diff / AI 新增单测范围**。
> **结论 3**：将离线 AST 变异引擎直接跑在真实开源纯 Python 模块 `psf/requests/src/requests/structures.py`（130 行，15 变异体）上，空心 AI 烟雾套件以 **70.83%** 行覆盖率仅获 **46.67%（7/15）** 变异分（`BLOCK_COVERAGE_ILLUSION`），而真实行为测试集以 **79.17%** 行覆盖率获 **93.33%（14/15）** 变异分（`PASS`），双套件完整重放耗时约 **188ms**；但全仓商业 CI 变异耗时、大规模等价变异体人工排障工时与独立第三方盲评仍标为**「未验证」/「未评」**。

---

## 1. 实测背景与真实开源语料

R38 交付的离线门禁 `experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py` 此前仅在 15 变异体的合成订单函数上验证，尚未在真实人类生产单测上检验误报率（FPR）。本轮从 GitHub 上游拉取 3 个高质量 Python 开源项目的 **15 个生产测试文件**与 **1 个真实纯 Python 业务结构模块**，固化离线校验清单 `experiments/ai-test-mutation-and-tautology-gate/public_oss_tests/oss_test_manifest.json`（含上游 raw URL、许可证、完整 SHA-256 与 30 例真实提取函数 + 10 例空心 AI 负样本）。

| 仓库（许可证） | 抽样文件数 | 基线扫描函数（R38） | 纠偏扫描函数（R50） | R38 基线误报 | R50 纠偏后误报 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `pallets/click`（BSD-3-Clause） | 5 | 278 | 277 | 4（1.44%） | **0（0.00%）** |
| `encode/httpx`（BSD-3-Clause） | 5 | 87 | 87 | 0（0.00%） | **0（0.00%）** |
| `psf/requests`（Apache-2.0） | 5 | 329 | 329 | 14（4.26%） | **6（1.82%）** |
| **合计（15 文件）** | **15** | **694** | **693** | **18（2.59%）** | **6（0.87%）** |

> 注：完整 15 文件 SHA-256 见 `experiments/ai-test-mutation-and-tautology-gate/public_oss_tests/oss_test_manifest.json` 的 `upstream_files` 字段。

---

## 2. R38 原始规则在真实开源单测上的 5 类误报根因与纠偏

| 误报根因 | 真实命中样本 | R38 原始缺陷 | R50 纠偏规则 | 纠偏前后影响 |
| --- | --- | --- | --- | --- |
| 1. AST 嵌套函数误采 | `click/tests/test_context.py::test_callback` | 用 `ast.walk` 扫描所有 `test_*` 定义，把外层测试内嵌的回调辅助函数误当独立测试 | 仅收集 pytest 可收集的模块顶层 `test_*` 与类方法 `test_*` | 消除 1 例 `NO_ASSERTIONS` 误报，扫描数 `694 -> 693` |
| 2. 漏认告警断言 | `click/tests/test_arguments.py::test_duplicate_names_warning` | 仅把 `raises`/`fail`/`assert*` 计为断言，漏掉 `pytest.warns` / `deprecated_call` | 将 `warns`、`deprecated_call` 纳入有效期望调用 | 消除 1 例 `NO_ASSERTIONS` 误报 |
| 3. 环境夹具误计 Mock | `click/tests/test_arguments.py::test_bytes_args` | 将所有 `setattr`（含 `monkeypatch.setattr(sys, ...)`）一并计入 `mock_count >= 3` | 仅统计 `Mock`/`MagicMock`/`AsyncMock`/`patch`；`setattr` 仅在命中 `target_symbols` 时拦 SUT Mock | 消除 1 例 `OVER_MOCKING` 误报 |
| 4. 内置迭代器可重入校验误判洗白 | `requests/tests/test_requests.py::test_cookie_as_dict_{keys,values,items}` | `assert list(keys) == list(keys)` 被误判为 `ASSERTION_LAUNDERING` | 豁免纯内置容器转换（`list`/`tuple`/`set`/`frozenset`/`dict`）对简单变量/属性的二次消费校验；仍 100% 拦截 `calc(x) == calc(x)` 与 `svc.compute(x) == svc.compute(x)` | 消除 3 例 `ASSERTION_LAUNDERING` 误报 |
| 5. 显式类型/属性契约测试误判弱断言 | `click` `test_when_argument_decorator_is_used_multiple_times_cls_is_preserved`、`requests` `test_binary_put` / `test_json_encodes_as_bytes` / `test_cookie_policy_copy` / `test_max_age_valid_int` / `test_prepared_request_hook` | 所有仅含 `isinstance`/`hasattr` 的测试一刀切报 `WEAK_ASSERTION` | 仅在测试**不含** `is not None`/`>= 0`/裸 truthy 弱断言时，放行自定义领域类、`bytes`/`bytearray` 或函数名显式声明类型/属性契约的校验；空心 `assert res is not None; assert isinstance(res, int)` 仍 100% 拦截 | 消除 6 例 `WEAK_ASSERTION` 误报 |
| 6. 遗留「不抛异常即通过」烟雾测试（保留告警） | `requests/tests/test_requests.py` 6 例（`test_entry_points`、`test_decompress_gzip`、`test_unicode_get`、`test_unicode_header_name`、`test_pyopenssl_redirect`、`test_redirect_with_wrong_gzipped_header`） | 确实无任何 `assert` / `raises` / `warns` | **不强行豁免**，保留为 0.87% 残余告警，并在工程指南中强制要求按 **PR Diff 增量作用域**启用 | 明确工具边界：不误导读者将其全量套用于老旧测试仓 |

### Before vs After 误报率（FPR）与空心 AI 检出率（TPR）对照

| 评测维度 | R38 基线 (`baseline_r38`) | R50 纠偏 (`calibrated`) | 变化 |
| --- | ---: | ---: | ---: |
| 全量 15 开源文件 FPR | `18 / 694`（`2.59%`） | **`6 / 693`（`0.87%`）** | 相对下降 **66.7%**（14/15 文件 `0.00%`） |
| 离线清单 30 例真实开源精选回放 | `18 / 30` 告警 | **`6 / 30` 告警**（全为遗留无断言烟雾测试） | 误报清零非烟雾类 12/12 |
| 10 例空心 AI 单测负样本 TPR（覆盖全部 5 类规则） | `9 / 10`（`90.0%`，漏 `AsyncMock`） | **`10 / 10`（`100.0%`）** | 检出率提升 `+10.0pp` |

---

## 3. 真实开源纯 Python 模块 AST 变异实测与官方工具反例核查

### 3.1 `psf/requests/src/requests/structures.py`（`sha256: ba9460c39078...`）离线实测

使用同一离线 AST 变异引擎直接对上游 `CaseInsensitiveDict` + `LookupDict`（130 行，Apache-2.0，仅替换相对导入为标准库 `collections.abc`）注入 15 个单点变异体：

| 测试套件 | 基线通过 | 行覆盖率 | 变异体杀伤 | 变异分数 | 门禁结论 |
| --- | --- | ---: | ---: | ---: | --- |
| 空心 AI 烟雾套件（仅执行路径 + `is not None`） | PASS | `70.83%`（17/24） | `7 / 15`（8 存活） | **`46.67%`** | `BLOCK_COVERAGE_ILLUSION` |
| 真实行为测试套件（对应 `test_structures.py` 核心断言） | PASS | `79.17%`（19/24） | `14 / 15`（1 存活） | **`93.33%`** | `PASS` |

- 双套件完整变异实跑总耗时约 **188ms**；行为套件唯一存活的变异体为 `M13 L112 [RETURN_VALUE] return self.__dict__[key] -> return None`（位于 `LookupDict.__getattr__`），直观暴露出测试未覆盖属性访问路径。
- 该实测从正反两个方向印证：**高行覆盖率不等于高缺陷拦截率，反之亦然（79.17% 行覆盖率仍可达成 93.33% 变异杀伤率）**。

### 3.2 `mutmut` / `Stryker` / `Meta ACH` 一手边界与工程反例

核查官方实现与社区实测反例，收敛生产级变异测试的硬约束：

1. **等价变异体噪音（Meta ACH，`arXiv:2501.12862`）**：Meta 在 10,795 个 Android Kotlin 类上生成 9,095 个定向变异体与 571 个隐私测试（工程师采纳率 **73%**），但原始 LLM 等价变异体检测器仅达 precision `0.79` / recall `0.47`（经预处理后才升至 `0.95` / `0.96`），说明朴素语法变异若不做等价过滤会带来显著人工排障噪音。
2. **全仓运行时间爆炸（CircleCI，2026-06-25）**：变异测试耗时按 `变异体数 × 测试集耗时` 乘性放大（60 秒测试集 × 1,000 变异体 ≈ 16 小时）；薄封装、ORM 映射与 I/O 胶水层收益极低，应聚焦分支/算术/状态机逻辑。
3. **`mutmut 3.5.0` 真实落地摩擦（Spec Kitty，2026-09-30）**：`--max-children 16` 会因 pytest fork 开销提前撞墙；日志/版本号/格式化字符串常需 `# pragma: no mutate` 豁免（超过 10% 即应复审）；子进程 CLI 测试会触发 `mutmut 3.5.0` trampoline `NoneType` 缺陷，AST 遍历测试易触发 30 秒单测超时。
4. **增量 Diff 作用域是唯一可行默认项（TestJack `arXiv:2610.10619`；Stryker 实践）**：只对本轮模型改动文件运行变异测试（如 Stryker `coverageAnalysis: "perTest"` + `mutate` 白名单排除字面量变异），并将防御性代码与规格必需断言分层报告。

---

## 4. 谁该用、谁不该用与未验证边界

- **优先启用静态坏味审计（Diff 作用域）**：凡是 PR 中由 AI 批量生成或大改的 Python 单测文件，先跑 `check_ai_test_mutation_gate.py audit-tests --fail-on-smells`（默认 `calibrated` 模式），耗时毫秒级、在 14/15 真实开源测试文件上 `0.00%` 误报。
- **优先启用增量变异测试**：计费、折扣、权限、协议解析、状态机等纯逻辑/高分支核心模块，按本轮 Diff 增量跑 `mutmut` / `Stryker` / `PIT`（目标变异分 `>= 80%`）。
- **不适合 / 禁止直接套用**：① 遗留人类测试仓全量开启 `NO_ASSERTIONS` 阻断（会误杀 ~0.9% 历史「不抛异常即通过」烟雾测试）；② I/O 胶水层、薄 ORM 封装或子进程集成测试强跑全仓变异测试；③ 被测实现本身尚存未知 Bug 时，高变异分只会锁死错误实现。
- **未验证 / 未评边界**：全仓大型商业 CI 环境下 `mutmut` / `Stryker` 集群运行耗时、长期维护中人工排查等价变异体的真实工时成本标为**「未验证」**；本轮本地盲评后端不可用，独立第三方模型盲评标为**「未评」**。

## 5. 可复验命令

```bash
# 1. 运行 22 项常规与 -O 安全自测（含真实开源重放与缺失/损坏输入回归）
python experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py --selftest
python -O experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py --selftest

# 2. 离线重放 R38 基线 vs R50 纠偏（真实开源 FPR + 空心 AI TPR + requests/structures.py 变异对照）
python experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py replay-oss

# 3. 运行合成订单函数演示
python experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py demo-synthetic
```

## 来源

- [Meta ACH（arXiv:2501.12862，FSE 2025 Industry Track）](https://arxiv.org/abs/2501.12862)
- [CircleCI：What is Mutation Testing?（2026-06-25）](https://circleci.com/blog/what-is-mutation-testing/)
- [Spec Kitty：Run Mutation Tests Locally（mutmut 3.5.0 实操与陷阱，2026-09-30）](https://docs.spec-kitty.ai/development/testing/run-mutation-tests/)
- [TestJack（arXiv:2610.10619，2026-10）](https://arxiv.org/pdf/2610.10619)
- [OneUptime：Mutation Testing Strategies with Stryker（2026-01-30）](https://oneuptime.com/blog/post/2026-01-30-mutation-testing-strategies/view)
- 上游真实开源语料：`pallets/click`（BSD-3-Clause）、`encode/httpx`（BSD-3-Clause）、`psf/requests`（Apache-2.0），完整 raw URL 与 SHA-256 固化于 `experiments/ai-test-mutation-and-tautology-gate/public_oss_tests/oss_test_manifest.json`
