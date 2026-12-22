# LLM-as-a-Judge 迎合偏差与位置偏差离线校准器

> 对应文档：`docs/22-agent-evaluation.md` §6、`docs/09-review-and-quality.md` §3.5、`docs/research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md`  
> 运行依赖：纯 Python 3 标准库（零外部包、零联网请求、零 `assert` 语句）

用于对代码评审与自动评测的 LLM-as-a-Judge 日志执行三项离线准入校准：

1. **逐项迎合偏差校准（`calibrate-pointwise`）**：支持内联 `gold_valid` 或通过 `--gold-jsonl` 直接关联 `docs/22` `run_ab_eval.py --export-jsonl-dir` 导出的确定性真值（`task_id` → `verified_pass`），兼容布尔票、`"PASS"/"FAIL"` 字符串裁决及 `0–10` 数值打分（`--pass-score`）；分算各评审员 `TPR` / `TNR`，拦截总准确率虚高但 `TNR` 塌缩的迎合型评审员，量化对比**单评审员 vs 多数投票 vs 少数票否决（Minority-Veto）**的 `TNR` 增益与 `FNR` 误杀成本，并输出 Rogan-Gladen 患病率偏差校准值。
2. **成对位置偏差审计（`calibrate-pairwise`）**：兼容归一化 `winner_ab`/`winner_ba` 与盲评原始槽位日志（`first_call_slot`/`swapped_call_slot` 的 `SLOT_1`/`SLOT_2`/`TIE`），统计 `position_consistency`、首因翻转（`primacy_flips`）、近因翻转（`recency_flips`）、半平局翻转（`half_tie_flips`）及全 `TIE` 退化塌缩，并按 `quality_gap` 分层。
3. **评测目录批量门禁（`audit-panel-dir`）**：自动扫描目录内 `*pointwise*.jsonl`、`*pairwise*.jsonl`（及可选 `*gold*.jsonl`），并原生解析 `universal_blind_eval` 产出的成对换序 `ab-compare`（`runs[{swapped, winner, criticModel, reportedResponse}]`，自动提取分数差做 `small`/`large` 分层）与单点 `blind-review`（对比裸模型 `reportedVerdict` 与确定性证据门禁 `verdict`/`overriddenToFail`）`.json` 回执；内置越根符号链接与 Windows NTFS 目录联接点 `PATH_ESCAPE`（退出码 `2`）阻断。

## 快速运行

```bash
# 1. 运行内置 32 项自测（兼容 python -O 与 --json）
python -B -O experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py --selftest --json

# 2. 关联 docs/22 run_ab_eval.py 导出的确定性真值 JSONL 校准多格式评审团
python -B experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py calibrate-pointwise \
  judge_votes.jsonl --gold-jsonl candidate_and_baseline_gold.jsonl --pass-score 7.0 --veto-k 1 --json

# 3. 审计原始盲评槽位互换日志或整目录评审回执（退出码 0=通过，2=门禁/越界拦截，1=输入错误）
python -B experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py calibrate-pairwise swapped_slots.jsonl --json
python -B experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py --json audit-panel-dir path/to/eval_logs
```

## 适用边界与证据层级

- **外部开源仓与 150 份真实盲评回执回放**：除三外部仓（`bottle@4bf4816`、`Python-Markdown@748c156`、`oil-ui@6abfc51`）串联外，已对 150 份真实历史 `universal_blind_eval` 回执完成离线校准——`97` 对 `ab-compare` 换序实测 `position_consistency = 91.75%`（翻转 `8` 对、`13` 对双平局），`53` 份单点 `blind-review` 中裸 LLM 对 `33` 份缺陷样本误判通过 `27` 次（裸 `TNR = 18.18%`、`agreeableness_gap = +81.82%`，确定性证据回执门禁全部否决拦截，详见 [`docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md`](../../docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)）。
- **本仓确定性自测**：`32/32` 双模式（标准与 `python -O`）通过。
- **他仓采用与未验证边界**：**他仓采用 = `0`**，**独立盲评未评（`UNREVIEWED`）**；在线多模型 API 实时盲评账单/延迟及超大规模工业 PR 流上少数票否决的人工复核工时增幅仍标为**「未验证」**。
