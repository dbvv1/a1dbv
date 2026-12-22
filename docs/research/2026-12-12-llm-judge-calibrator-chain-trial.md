# 2026-12-12 LLM-as-a-Judge 跨模块校准链实测（`09` + `22` → `calibrate_llm_judge.py`）

**结论**：按 [09 · 评审、测试与质量门禁](../09-review-and-quality.md#llm-as-a-judge-迎合偏差与位置偏差预埋缺陷校准顺序互换与少数票否决) 与 [22 · Agent 评估与基准](../22-agent-evaluation.md#迎合偏差位置偏差与少数票否决校准门槛) 入口实测 [`calibrate_llm_judge.py`](../../experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py) 时，修改前在 10 组真实评审日志异常与门禁绕过边界用例上仅通过 **`0/10`**（空成对日志静默 `PASS`、`"gold_valid":"false"` 被 `bool()` 误转为 `True`、重复 `item_id`/`(pair_id,judge_id)` 静默双计、全 `TIE` 摆烂裁判 `100%` 通过、高缺票率抬高 `TNR` 假绿、无缺陷单类金标误诊为迎合塌缩、Windows UTF-8 BOM 与空格崩溃、非法阈值与 `veto_k` 越界不拦截且抛原始 Traceback）。修复后同一 10 组用例 **`10/10`** 通过，离线自测由 `14/14` 扩至 **`20/20`**（常规与 `python -O` 均通过，零 `assert`）。
**证据分层与未验证边界**：本轮属**样板自测 + 真实日志异常/绕过边界离线实测**；**他仓采用 = 0**；**独立第三方盲评未评（`UNREVIEWED`）**；在线多模型 API 盲评费用/延迟与真实工业 PR 人工复核工时增幅仍标为**未验证**（遵循 `AGENTS.md` L15/L16/L30/L55）。

## 1. 实际读者入口与两条实测任务

- **读者入口**：`docs/09-review-and-quality.md`（LLM-as-a-Judge 工程门槛与实践清单）与 `docs/22-agent-evaluation.md`（迎合偏差、位置偏差与少数票否决校准门槛）→ `experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py`。
- **任务 1（真实日志畸变与静默假绿绕过，C01–C08）**：覆盖空 JSONL、字符串 `"false"`、CI 重试产生的重复记录、全 `TIE` 拒判、高缺票率（9/10 缺陷缺票）、零缺陷单类金标，以及 Windows PowerShell 生成的 UTF-8 BOM + 带空格 winner 字段。
- **任务 2（CLI 参数与面板边界，C09–C10）**：验证非法阈值（`--min-tnr -0.5`、`--veto-k 0`）、缺失文件与 `--veto-k 5` 超出面板裁判人数时返回干净 `rc=1` 与明确 stderr 诊断（零原始 Traceback）。

## 2. 修改前后对照（Before `0/10` → After `10/10`）

| 用例 | 真实场景 | 修改前（Before） | 修改后（After） | 根因与改法 |
| :--- | :--- | :--- | :--- | :--- |
| `C01` | 空成对 JSONL 日志 | `PASS`（`rc=0`，**假绿**） | 拒绝（`rc=1`，stderr 报错） | `load_*_jsonl` 与 `evaluate_*` 强制非空校验 |
| `C02` | `gold_valid: "false"` 字符串 | 静默强转为 `True`（**缺陷变合格**） | 抛出 `ValueError` | 强制 `isinstance(raw["gold_valid"], bool)` |
| `C03` | 逐项 JSONL 重复 `item_id` | 静默双计 | 抛出 `ValueError` | 维护 `seen_ids` 拦截重复记录 |
| `C04` | 成对 JSONL 重复 `(pair_id, judge_id)` | 静默双计 | 抛出 `ValueError` | 维护 `seen_keys` 拦截重复记录 |
| `C05` | 10 题全判 `TIE` 的摆烂裁判 | `PASS`（`100%` 一致，**假绿**） | `FAIL`（`EXCESSIVE_TIE_COLLAPSE`） | 新增 `tie_rate` 与 `--max-tie-rate`（默认 `0.50`） |
| `C06` | 9/10 缺陷弃权（`null`）的裁判 | `PASS`（`TNR=1.0`，**假绿**） | `FAIL`（`EXCESSIVE_MISSING_VOTES`） | 新增 `missing_rate` 与 `--max-missing-rate`（默认 `0.20`） |
| `C07` | 0 缺陷单类金标集 | 误报 `SINGLE_JUDGE_AGREEABLENESS_COLLAPSE` | `FAIL`（`INSUFFICIENT_GOLD_CLASSES`） | 显式校验正/负类金标均非零 |
| `C08` | Windows UTF-8 BOM + `" A "` | 崩溃（`rc=1`，原始 Traceback） | `PASS`（`rc=0`，2 组正常解析） | `encoding="utf-8-sig"` + `.strip().upper()` |
| `C09` | 非法阈值 `--min-tnr -0.5 --veto-k 0` 与缺文件 | 参数静默放行 / 缺文件抛 Traceback | 均干净返回 `rc=1` 无 Traceback | 入口校验 `[0,1]` / `>=1` 并捕获输入异常 |
| `C10` | `--veto-k 5` 超过 1 人面板数 | 静默跑出 `veto_TNR=0.00%` | 干净返回 `rc=1`（`veto_k exceeds panel`） | 校验 `veto_k <= len(judge_names)` |

## 3. 适用边界与已知局限

- **何时适用**：把 LLM-as-a-Judge 接入 PR 阻断或模型 A/B 选型前，用预埋缺陷金标集与 A/B 互换日志做离线准入体检（退出码 `0`=通过、`2`=门禁拦截、`1`=输入/参数错误）。
- **何时不适用 / 未验证**：本脚本只校验离线布尔/成对日志，**不能**替代人工标注金标质量审查，**不能**检测金标泄漏或裁判同源共谋，也不覆盖在线多模型 API 费用、延迟与真实工业 PR 集人工复核工时增幅（均标为**未验证**）。
