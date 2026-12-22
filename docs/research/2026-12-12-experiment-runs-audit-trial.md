# 2026-12-12 `docs/19-experiments.md` §11 同题对照防自欺脚本实测与边界验证

**结论（前三行）**：
- 直接提取 `docs/19-experiments.md` §11 原样脚本 `audit_experiment_runs.py` 实测 6 组常见实验数据缺陷场景仅 **1/6 通过**（重复 `task_id` 静默折叠、0.80 冷热缓存温差混杂与 `known_bad_rejected=False` 假绿零告警、空 JSONL 静默 `rc=0`、Windows UTF-8 BOM 及坏 JSONL/缺文件抛原始 Traceback `rc=1`）。
- 修复并写回实际读者入口 `docs/19-experiments.md` §11 后，直接从文档重提脚本复测 **6/6 全通**，并在第二组 4 场景边界套件（10/10 全冷平局、配对显著退步方向区分、5 题 `1/5 vs 5/5` `p=0.125` 小样本不可判优、非法参数与缺 `task_id` 退码 `2`）达到 **4/4 全通**（正常与 `python -O` 模式均通过）。
- **证据分层与未验证边界**：本轮为**文档代码直提实测 + 样板对照验证**，**他仓采用 = 0**，**独立第三方盲评未评（`UNREVIEWED`）**；离线脚本无法替代真实交错采集与防泄题隔离，跨模型在线延迟分布与真实云端计费账单标为**未验证**。

## 1. 实际读者入口与验证方法

- **读者入口**：[`docs/19-experiments.md`](../19-experiments.md#11-在自有仓库跑同题对照实验的防自欺脚本冷热缓存分离--坏版必红校准) §11。
- **遵循条款**：`AGENTS.md:L15`（默认先装、先试，再写）与 `AGENTS.md:L55`（正常情况、失败和缺失输入都要测）。
- **复现方式**：不新建独立检查器脚本，直接用正则提取 `docs/19-experiments.md` §11 的 `python` 代码块写入临时文件，以真实 `python` / `python -O` 子进程分别运行修改前后的两套对照数据（套件 A：6 场景缺陷基线；套件 B：4 场景边界验证）。

## 2. 修改前 vs 修改后实测对照（套件 A：6 场景）

| 场景 | 输入特征 | 修改前（原样提取） | 修改后（写回 §11 重提） | 耗时（改前 / 改后） |
| --- | --- | --- | --- | --- |
| S1 重复 `task_id` | 基线 2 题，候选重复 2 行 `T1` 共 3 行 | **FAIL**（`rc=0`，`set` 折叠放行，候选报 `tasks=3, strict_passed=3`） | **PASS**（`rc=2`，`Error: c1.jsonl contains duplicate task_id(s): ['T1']`） | 71.4ms / 378.2ms |
| S2 缓存温差 + 坏版假绿 | 基线缓存 5% vs 候选 85%（差 0.80），候选 2 题 `known_bad_rejected=False` | **FAIL**（`rc=0`，无混杂告警、无 `known_bad_failed` 分项） | **PASS**（`--fail-on-confound` 返回 `rc=1`，输出 `cache_hit_gap=0.8`、`known_bad_failed=2`、2 条 `confound_warnings`、`CONFOUNDED_OR_INVALID_CALIBRATION`） | 70.1ms / 276.9ms |
| S3 干净配对显著提升 | 基线 2/10 vs 候选 10/10，缓存 20% vs 22%，坏版全拒 | **PARTIAL**（`rc=0`，无配对分歧对与精确 McNemar p 值） | **PASS**（`rc=0`，`base_only_pass=0, cand_only_pass=8`，`mcnemar_exact_p=0.007812`，`STATISTICALLY_SEPARATED_CANDIDATE_BETTER`） | 66.0ms / 223.6ms |
| S4 空 JSONL | 两臂均为 0 行空文件 | **FAIL**（`rc=0`，静默输出 `tasks=0, [0.0, 0.0]`） | **PASS**（`rc=2`，`Error: b4.jsonl has 0 records`） | 69.8ms / 301.5ms |
| S5 Windows UTF-8 BOM | 带 UTF-8 BOM 的合法 JSONL（PowerShell 常见输出） | **FAIL**（`rc=1`，`JSONDecodeError` 原始 Traceback） | **PASS**（`python -O` 下 `rc=0`，`strict_passed=1, mcnemar_exact_p=1.0`） | 77.3ms / 239.9ms |
| S6 坏 JSONL / 缺失文件 | 截断 JSON 行与不存在路径 | **FAIL**（均 `rc=1` 抛原始 Traceback） | **PASS**（均 `rc=2`，清晰 `Error:` 信息且无 Traceback） | 79.1ms & 77.9ms / 305.2ms & 231.9ms |

## 3. 第二任务边界验证（套件 B：4 场景）

1. **B1 全冷缓存 10/10 平局（复用 `xyflow`/`svelte` 双臂持平形态）**：两臂均 `10/10`、`cache_hit_ratio=0.0` -> `rc=0`，`mcnemar_exact_p=1.0`，`verdict_hint="NOISE_OR_INCONCLUSIVE (McNemar p>=0.05 and 95% CI overlap)"`（214.2ms）。
2. **B2 候选显著退步方向区分**：基线 `10/10` vs 候选 `2/10` -> `rc=0`，`base_only_pass=8`，明确输出 `STATISTICALLY_SEPARATED_BASELINE_BETTER`，防止把显著退步误读为通用 `STATISTICALLY_SEPARATED`（204.9ms）。
3. **B3 5 题小样本边界**：基线 `1/5` vs 候选 `5/5` -> `rc=0`，`mcnemar_exact_p=0.125`，`confidence_intervals_overlap=true`，正确阻断小样本草率下结论（260.5ms）。
4. **B4 非法 CLI 阈值与缺失字段**：`--max-cache-gap 1.5` 与缺 `task_id` 行均返回 `rc=2` 与清晰错误提示。

## 4. 返工记录与适用边界

- **返工**：首次改写后核对 §11 文字说明时发现小样本边界示例数值（`0.0625` vs 实测 `1/5 vs 5/5` 的 `0.125`）不一致，已即时对齐为实测值，确保文档文字与实际复测输出一致。
- **适用边界**：仅适用于已有规范字段 JSONL 的离线配对防自欺核查；不替代交错运行防缓存污染、防测试泄题或在线真实延迟/计费实测。
- **未验证项**：外部第三方仓库直接采纳率（当前为 `0`）、独立盲评（外部通道额度冷却，本轮标为**未评 `UNREVIEWED`**）。
