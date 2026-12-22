# 跨指引实测：离线同题 A/B 评测导出与实验防自欺统计审计桥接（docs/22 + docs/19）

> **结论**：按真实读者链路串联 `docs/22-agent-evaluation.md`（离线同题 A/B 评测与已知坏版校准脚本）与 `docs/19-experiments.md`（配对实验防自欺统计审计脚本）执行两个跨模块任务，修改前通过 **4/10**（用时 `2.595s`，暴露 6 处跨指引断链、未知成本崩溃与测试计数漏识），将 8 处原子修复写回两篇读者入口后通过 **10/10**（常规 `11.236s`、`python -O` `6.343s`，0 次返工）。
> **证据分层**：本记录属于**本地跨指引实测**（含 Python `unittest` 与 Node TAP 风格沙盒验收集）；**未验证**真实在线多模型交错采样、真实容器只读挂载隔离与线上账单实扣，**他仓采用数为 0**，**独立盲评状态：未评（`UNREVIEWED`）**。
> **不替代原则**：未新增合成检查器，所有改法直接写回两篇读者入口文档的嵌入式脚本并原样抽取复测。

---

## 1. 测试任务与读者入口

- **入口 A**：`docs/22-agent-evaluation.md` §5 离线同题 A/B 评测与已知坏版（Known-Bad Mutation）双向校准脚本。
- **入口 B**：`docs/19-experiments.md` §11 配对同题实验防自欺统计审计脚本（McNemar 精确检验、Wilson 95% CI、冷热缓存温差告警与坏版必红校验）。

### 任务 1（主跨模块任务：`docs/22` 评测 → 导出配对 JSONL → `docs/19` 统计审计）

1. **T1.1（端到端导出与配对统计）**：用 `docs/22` 在 6 道配对任务上跑 baseline（`0/6`）vs candidate（`6/6`），经 `--export-jsonl-dir` 直接输出 `baseline.jsonl` / `candidate.jsonl` 交给 `docs/19 --fail-on-confound`，验证产出 `STATISTICALLY_SEPARATED_CANDIDATE_BETTER` 与 `cand_only_pass=6`。
2. **T1.2（未知成本 `cost_usd: null` 透传不崩溃）**：当某条 trial 缺失 `api_usd` 时，`docs/22` 导出 `cost_usd: null`；验证 `docs/19` 不因 `float(None)` 抛 `TypeError`，而是如实输出 `total_cost_usd: null` 与 `unknown_cost_tasks: 1`。
3. **T1.3（Node.js `node --test` / TAP 输出识别）**：验证 `docs/22` 能识别 `# pass 3` / `# skipped 0` 计数，不再误报 `ZERO_TESTS_EXECUTED`。
4. **T1.4（缓存温差混杂跨指引传导）**：`docs/22` 记录 `input_tokens` 与 `cache_read_tokens`（baseline `0%` vs candidate `90%`）并导出，验证 `docs/19 --fail-on-confound` 拦截 `CACHE_CONFOUNDING` 并返回 `rc=1`。
5. **T1.5（假绿验证器校准阻断）**：永真验证器在已知坏版上通过时，`docs/22` 抛出 `INVALID_VERIFIER_FALSE_GREEN` 并返回 `rc=1`。
6. **T1.6（内置 Demo 向后兼容）**：不传 `--config` 运行 `docs/22` 内置演示，保持 `rc=0`。

### 任务 2（第二个真实任务：坏输入、防篡改与跳过测试边界）

1. **T2.1（负数成本/Token 校验）**：`cost_usd: -0.5` 等非法负数输入必须被 `docs/19` 拦截并返回 `rc=2`，不能静默放行。
2. **T2.2（受保护测试文件防篡改）**：候选补丁试图改写 `test_calc.py` 时，被 `docs/22` 阻断并记录 `TAMPERED_PROTECTED_TEST`。
3. **T2.3（缺失配置与未配对题集）**：缺失 `--config` 文件与未配对 `task_id` 集合均返回 `rc=2`。
4. **T2.4（`# skipped 1` 零退出码防假绿）**：TAP 输出含 `# skipped 1` 且退出码为 `0` 时，`docs/22` 必须判失败并记录 `SKIPPED_TESTS_DETECTED:1`。

---

## 2. 修改前后实测对比

| 用例 | 修改前（Before） | 修改后（After 常规 / `python -O`） | 关键实测证据 |
| :--- | :--- | :--- | :--- |
| **T1.1** `docs/22` 导出 → `docs/19` 审计 | **FAIL**（无 `--export-jsonl-dir`，`r22_rc=2`） | **PASS** | `r22_rc=0, r19_rc=0`，`STATISTICALLY_SEPARATED_CANDIDATE_BETTER` |
| **T1.2** `cost_usd: null` 未知成本透传 | **FAIL**（`docs/19` 报 `TypeError`, `rc=2`） | **PASS** | `total_cost_usd=null`, `unknown_cost_tasks=1`, `rc=0` |
| **T1.3** Node TAP `# pass 3` 识别 | **FAIL**（`ZERO_TESTS_EXECUTED`, `rc=1`） | **PASS** | `r22_rc=0`，正确解析 `# pass 3` |
| **T1.4** 缓存温差混杂传导 | **FAIL**（无法导出 token 计数，`r22_rc=2`） | **PASS** | `r19_rc=1`，`CACHE_CONFOUNDING`（gap `0.9000 > 0.2000`） |
| **T1.5** 假绿验证器校准阻断 | **PASS** | **PASS** | `INVALID_VERIFIER_FALSE_GREEN`, `rc=1` |
| **T1.6** 内置 Demo 兼容 | **PASS** | **PASS** | `rc=0` |
| **T2.1** 负数 `cost_usd: -0.5` 拦截 | **FAIL**（`docs/19` 静默通过，`rc=0`） | **PASS** | `r19_rc=2` 拒绝负数成本 |
| **T2.2** 受保护测试防篡改 | **PASS** | **PASS** | `TAMPERED_PROTECTED_TEST:test_calc.py` |
| **T2.3** 缺配置 + 未配对题集 | **PASS** | **PASS** | 两者均返回 `rc=2` |
| **T2.4** TAP `# skipped 1` 拦截 | **FAIL**（校准未识别 TAP 格式，`rc=1`） | **PASS** | `SKIPPED_TESTS_DETECTED:1` |
| **合计 / 耗时 / 返工** | **4/10** · `2.595s` | **10/10** · `11.236s`（`-O`: `6.343s`）· **0 次返工** | 两篇读者入口原样抽取复测全过 |

---

## 3. 写回读者入口的有效改法

1. **`docs/22-agent-evaluation.md`**：
   - `TrialInput` 新增向后兼容的可选字段 `task_id`、`input_tokens`、`cache_read_tokens`，输出中显式携带 `known_bad_rejected: true`。
   - 新增 `export_arm_jsonl` 与 `--export-jsonl-dir` CLI 参数，直接产出可供 `docs/19` 消费的 `<arm>.jsonl`。
   - 扩展 `_parse_verifier_counts` 支持 Node.js `node --test` / TAP 格式（`# pass N`、`# skipped N`），并补齐 UTF-8 控制台输出配置。
2. **`docs/19-experiments.md`**：
   - 新增 `_non_neg_int` 与严格 `cost_usd` 校验：支持 `cost_usd: null` 并统计 `unknown_cost_tasks`（存在未知成本时 `total_cost_usd: null`，避免静默按 0 计费或 `TypeError` 崩溃），拒绝负数/非有限数成本与负数 token（返回 `rc=2`），补齐 UTF-8 `reconfigure`。

---

## 4. 适用边界与未验证声明

- **离线沙盒与统计审计边界**：`docs/22` 仅覆盖 `pytest`、`unittest` 与 TAP（`# pass` / `# skipped`）计数输出，不替代容器级网络/文件系统隔离；`docs/19` 仅审计离线 JSONL 的配对、成本与缓存温差，不能证明采集阶段未发生测试题泄漏。
- **未验证范围**：未执行真实在线多模型同预算交错运行；外部第三方仓库采用数为 `0`；独立盲评尚未执行（`UNREVIEWED`）。
