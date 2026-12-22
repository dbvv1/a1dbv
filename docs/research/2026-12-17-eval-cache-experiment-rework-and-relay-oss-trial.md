# 缓存成本诊断、双向 A/B 评测、防伪重复统计、14 天返工率与薄中转回执 7 模块真实仓库实测（2026-12-17）

**结论 1（跨 7 模块评测与采纳审计链路打通）**：按原样指南在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 Node.js ESM `oil-ui@6abfc51` 上串联 `docs/02` 缓存前缀/真实成本诊断 → `docs/22` 双向坏版校准 A/B 评测 → `docs/19` 配对统计防自欺审计 → `docs/11` 14 天 Git 返工率统计 → 未修改 `scripts/validate_relay.py` / `validate_task.py` / `prepare_git_delivery.py` 时，32 项探针仅过 **`16/32`**（主试验 `12/24`、第二独立任务 `4/8`）；合并根因修复后 **`32/32`** 全通过。
**结论 2（暴露并修复的四类方法学与工程失真）**：① `docs/22` 导出 `Pass^k`（`task#run1..k`）喂给 `docs/19` 时，`docs/19` 把 2 道题 × 3 次重复当成 `N=6` 道独立题计算精确 McNemar（伪造 `p=0.03125 < 0.05` 显著胜出，实为 `N=2, p=0.50` 无效小样本），且未区分 Anthropic 互斥 `cache_write_tokens` 与 OpenAI/Gemini 包含式 `input_tokens`（致命中率偏离近 2 倍），同时 `docs/22` 在 Windows 未锁 `core.autocrlf=false` 破坏隔离 worktree LF 夹具且斜杠臂名（如 `codex/low`）导出未纳入异常捕获；② `docs/02` `diff_cache_prefix.py` 漏扫 Gemini `systemInstruction`/`toolConfig`/`generationConfig`/`contents` 与 Anthropic `output_config.effort`/OpenAI `reasoning_effort`，且缺小节标题承诺的 `--cost-summary` 单次解决真实总成本核算；③ `docs/11` `measure_14d_rework.py` 按 `(ts, sha, subj)` 排序导致同秒先 `feat` 后 `fix` 提交被随机 SHA 字典序颠倒漏检返工，缺 `--anchor-head` 致使固定历史快照扫出 `0` 提交，且把 `feat: support RFC 6902 JSON patch` 中的名词 `patch` 误判为缺陷返工。
**结论 3（适用边界与证据分级）**：本轮属本仓 `196` 项核心单测回归（样板自测）+ 三座外部真实仓库隔离 worktree 端到端实测（他仓实做），**他仓采用 = 0**；本地双 CLI 处周配额 `429` 冷却窗口，**独立盲评 = 未评（`UNREVIEWED`）**，离线请求前缀与公开费率算术不替代服务端真实账单实扣。

## 1. 测试对象与 7 模块串联入口

- **主试验仓库（24 项探针，`A1–A6`、`B1–B8`、`C1–C10`）**：`bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（`test.test_stpl` 48 项单测）与 `Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（`test_emphasis` 49 项单测 + 120 天真实提交历史）。
- **第二独立任务复用（8 项探针，`R1–R8`）**：`oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（Node.js `v22.23.2` `node --test` ESM 验证器 + `test_build_explorer` 67 项单测 + 120 天真实提交历史）。
- **串联的 7 个模块（后 3 项外加 `check_repo`/`check_public` 为完全未修改的仓库实际入口）**：
  1. [`docs/02-models-and-cost.md`](../02-models-and-cost.md) `diff_cache_prefix.py`
  2. [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md) `run_ab_eval.py`（含 `--export-jsonl-dir`）
  3. [`docs/19-experiments.md`](../19-experiments.md) `audit_paired_experiment.py`
  4. [`docs/11-community-pulse.md`](../11-community-pulse.md) `measure_14d_rework.py`
  5. **未修改** `scripts/validate_relay.py`（`dispatch-check` 与 `return-check`）
  6. **未修改** `scripts/validate_task.py`
  7. **未修改** `scripts/prepare_git_delivery.py`（及 `scripts/check_repo.py`、`scripts/check_public.py`）

## 2. 原样指南（`before`）vs 修复后指南（`after`）逐组结果

| 检查组 | 关键探针与暴露的真实失效（`before`） | 根因修复（`after`） | `before` | `after` |
| :--- | :--- | :--- | :---: | :---: |
| **Group A**（`docs/02` 缓存前缀与单次通过总成本，`A1–A6`） | `A2` Gemini 载荷 `canonical_chunks` 为空致 `systemInstruction` 突变漏检；`A3` `output_config.effort` 与 `reasoning_effort` 换档漏检；`A4` `--jsonl` 消息清空截断仍报 `broken_transitions=0`；`A5` 缺 `--cost-summary` | 补齐 `generationConfig`/`systemInstruction`/`toolConfig`/`contents`、`output_config` 与 `reasoning_effort`；`--jsonl` 将 `history_truncated` 与 `0` 字节载荷计入断裂；新增 `--cost-summary` 汇总含失败尝试在内的单次解决真实总成本 | `2/6` | **`6/6`** |
| **Group B**（`docs/22` 双向 A/B → `docs/19` 统计防自欺桥接，`B1–B8`） | `B2` Windows `git worktree add` 未设 `core.autocrlf=false` 改坏 `bottle` `.tpl` 夹具、斜杠臂名 `codex/low` 抛未捕获异常且 `../escape` 未拦截；`B3` 2 题 × `Pass^3`（6 行）被当 `N=6` 独立题伪造 `p=0.03125` 判显著胜出；`B5` 漏计 `cache_write_tokens`（`0.50` 误算为 `0.9804`）且包含式 `input_tokens` 重复相加（`0.80` 误算为 `0.4444`） | `docs/22` 隔离 worktree 显式锁 `-c core.autocrlf=false`、安全转义斜杠臂名并阻断 `..` 路径逃逸、导出 `base_task_id`/`run_index`/`cache_write_tokens` 并纳入异常捕获；`docs/19` 按独立 `base_task_id` 聚合 `Pass^k` 后再算精确 McNemar 与 Wilson 区间，同时支持 `cache_write_tokens` 与 `--cache-accounting inclusive` | `3/8` | **`8/8`** |
| **Group C**（`docs/11` 14 天返工率 → 未修改薄中转/交付校验，`C1–C10`） | `C1` 同秒 `feat` 后紧跟 `fix`（`sha2 < sha1`）被元组字典序颠倒致 `fix_reworked=0`；`C2` 固定历史快照缺 `--anchor-head` 扫出 0 提交；`C3` `feat: support RFC 6902 JSON patch` 因含 `patch` 被误算缺陷返工 | `git log --reverse` 记录单调提交序号 `(ts, seq)` 保持真实拓扑序；新增 `--anchor-head` / `--ref` 锚定快照提交时间；对显式 `feat:`/`docs:`/`test:`/`chore:` 等非修复前缀过滤英文名词 `patch` 误报；产出四份审计构件直通未修改 `validate_relay`、`validate_task`、`prepare_git_delivery`、`check_repo` 与 `check_public` | `7/10` | **`10/10`** |
| **Reuse R1–R8**（Node.js `v22.23.2` ESM `oil-ui@6abfc51` 第二独立任务） | `R1` Gemini 3 轮轨迹 `--cost-summary` 不支持；`R2` `gemini/low` 斜杠臂名导出失败；`R3` `Pass^2` 伪重复与包含式缓存未对齐；`R4` 固定历史缺 `--anchor-head` | 同一版代码零额外特判：Node `node --test` ESM 双向坏版校准、`gemini/low` vs `gemini/high` 3 题 × 2 轮反伪重复审计、包含式 `0.80` 命中率、同秒返工与未修改 `validate_relay` / `prepare_git_delivery` 全部一次通过 | `4/8` | **`8/8`** |
| **合计** | `before` 耗时 `52.762s` | `after` 完整复验 | **`16/32`** | **`32/32`** |

## 3. 何时适用与何时不适用

- **何时适用**：团队按 [工具采用取舍](../decisions/tool-adoption.md) 评估模型升级、推理档位切换、新 Skill 或工作流改动时，离线核对请求缓存前缀未意外击穿、验证器能稳定杀死已知坏版、多次 `Pass^k` 未因伪重复夸大显著性，并在合入主干后跟踪 14 天文件返工率。
- **何时不适用 / 未验证边界**：① `diff_cache_prefix.py` 计算字节级前缀上限与公开牌价算术，不替代云厂商服务端 TTL 驱逐与真实账单；② `audit_paired_experiment.py` 要求配对题集在采集阶段已完成冷热缓存交错隔离，不能事后消除题面泄漏；③ `measure_14d_rework.py` 仅基于非 merge 提交标题与文件触达统计，不替代线上事故归因；④ **他仓采用 = 0**，**独立盲评 = 未评（`UNREVIEWED`）**。
