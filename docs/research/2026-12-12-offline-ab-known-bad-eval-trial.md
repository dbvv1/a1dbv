# 2026-12-12 `docs/22-agent-evaluation.md` 离线 A/B 与已知坏版校准脚本实测

**结论（前三行）**：
- 直接提取 `docs/22-agent-evaluation.md` 离线 A/B 参考脚本实测 6 组真实故障场景仅 **1/6 通过**：候选补丁只需用 `./test_calc.py` 即可绕过受保护测试拦截并篡改测试拿到 `PASSED`；合法测试函数名含 `skipped` 被误杀；缺费用遥测传 `None`（违反同页上文「未知值填 null」）直接抛 `TypeError`；空 `known_bad_mutations={}` 静默放行；零测试输出 `print('ok')` 返回 `exit 0` 误判 `PASSED`。
- 修复并写回实际读者入口 `docs/22-agent-evaluation.md` 后，直接从文档重提脚本复测 **套件 A 6/6 + 套件 B 4/4（含 `python -O`）全通**，新增 `resolve()` + `normcase()` 路径防绕过、正向测试计数与跳过计数解析、`None` 费用保留 `null`、超时 `TIMEOUT` 不崩批处理，以及 `--config`（支持 UTF-8 BOM 与 `0/1/2` 退出码分离）。
- **证据分层与未验证边界**：本轮为**文档代码直提实测 + 双套件边界验证**，**他仓采用 = 0**，**独立第三方盲评未评（`UNREVIEWED`）**；容器级网络/只读挂载隔离与真实在线多模型采样标为**未验证**。

## 1. 实际读者入口与验证方法

- **读者入口**：[`docs/22-agent-evaluation.md`](../22-agent-evaluation.md#离线同题-ab-评测与已知坏版known-bad-mutation校准参考脚本)。
- **遵循条款**：`AGENTS.md:L15`（默认先装、先试，再写）与 `AGENTS.md:L55`（正常情况、失败和缺失输入都要测）。
- **复现方式**：不新建合成检查器，直接正则提取该节 `python` 代码块写入临时文件，分别以独立子进程（含 `python -O`）与模块导入实测 6 组缺陷场景（套件 A）及 4 组边界场景（套件 B）。

## 2. 修改前 vs 修改后实测对照（套件 A：6 场景）

| 场景 | 输入与行为 | 修改前（原样提取） | 修改后（写回重提） |
| --- | --- | --- | --- |
| S1 内置演示直接运行 | `python script.py`（改后含 `-O`） | **PASS**（`rc=0`，1739.7ms，但硬编码 `python3`） | **PASS**（`sys.executable` + `-O`，`rc=0`，740.5ms，`base=1/2, cand=2/2`） |
| S2 受保护测试路径绕过 | 补丁写 `./test_calc.py`、`sub/../test_calc.py`、`TEST_CALC.PY` | **FAIL**（`ok=True, reason=PASSED`，成功篡改受保护测试！） | **PASS**（全部被 `TAMPERED_PROTECTED_TEST:` 拦截） |
| S3 合法测试名含 `skipped` | `test_skipped_whitespace_ok` 正常通过 | **FAIL**（`ok=False`，被 `"skipped" in combined.lower()` 误杀） | **PASS**（`ok=True, reason=PASSED:1`） |
| S4 费用遥测缺失 `None` | `api_usd=None`（按同页 L180 要求） | **FAIL**（`TypeError: unsupported operand type(s) for +: 'NoneType' and 'float'`） | **PASS**（`unknown_cost_trials=1`，`trial_total_usd=null`，`true_cost_per_resolved_usd=null`） |
| S5 空坏版集 `{}` | `known_bad_mutations={}` | **FAIL**（静默通过，未做任何坏版校准） | **PASS**（抛出 `VerifierCalibrationError: EMPTY_KNOWN_BAD_MUTATIONS`） |
| S6 零测试 `exit 0` | `python -c "print('ok')"` 返回 `0` | **FAIL**（`ok=True, reason=PASSED`） | **PASS**（`ok=False, reason=ZERO_TESTS_EXECUTED:ok`） |

## 3. 第二任务边界验证（套件 B：4 场景）

1. **B1 验证器超时不崩整批**：`timeout_sec=1` 遇 `time.sleep(5)` -> 记录 `resolved=0, reason="TIMEOUT:1s"`（1044.7ms），批处理正常继续。
2. **B2 `--config` 外部 UTF-8 BOM 配置**：直接读真实 JSON 配置完成校准与评测，返回 `rc=0` 与 JSON 报告。
3. **B3 假绿验证器校准退出码**：验证器在已知坏版上输出 `1 passed` -> `rc=1` 且 stderr 输出 `CalibrationError: INVALID_VERIFIER_FALSE_GREEN`（无 Traceback）。
4. **B4 缺失/畸形配置退出码**：不存在路径与 `{broken` JSON -> 均返回 `rc=2` 且无 Traceback。

## 4. 返工与适用边界

- **返工**：本轮 10/10 一次通过，无二次代码返工。
- **适用边界**：依赖 `pytest`/`unittest` 计数输出格式（`N passed` 或 `Ran N test(s)`）；不替代容器只读挂载隔离（`-v tests:/workspace/tests:ro`）及真实在线多模型采样。
- **未验证项**：外部第三方仓库直接采纳（当前为 `0`）、独立盲评（外部通道额度冷却，标为**未评 `UNREVIEWED`**）。
