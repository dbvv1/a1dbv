# 私有评测校准、LLM 裁判偏差与本地模型容量门禁三仓九模块实测（2026-12-17）

**结论（三行摘要）**：
1. 在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与多语言仓 `oil-oil/oil-ui@6abfc51` 隔离工作树中，将 `calibrate_eval_suite.py`、`calibrate_llm_judge.py`、`audit_local_llm_vram.py` 与 **6 套未修改下游验收工具**串联为 9 模块评测准入链，实测检查从修复前 **`2/32`（`34.52s`）提升至修复后 `32/32` 全绿（`91.00s`）**。
2. 三款离线门禁均完成无 `assert` 确定性自测扩充（`18/20/12` → 各 **`28/28`**，`python -B` 与 `python -B -O` 双模式合计 **`84/84`** 通过），补齐跨运行器双向校准与 `--export-ab-spec` 桥接、`--gold-jsonl` 多格式选票与原始槽位互换审计、`--hf-config` / `--serving-config` / `--scan-repo` 及越根符号链接／Windows NTFS 目录联接点 `PATH_ESCAPE` 阻断。
3. 证据严格分层：上述结果为**他仓公开源码隔离工作树实做 + 本仓确定性自测**；**他仓采用 = `0`**，**独立盲评未评（`UNREVIEWED`）**；外部企业仓生产容器在线重评、多模型实时 API 盲评账单/延迟与本地量化权重实跑吞吐（`tok/s`）均标为**「未验证」**。

## 1. 被测九模块链路与固定外部仓库

- **固定外部开源仓提交**：
  - 主测仓 A：`bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（Python 单文件微框架，`bottle.py` 约 `44,131` tokens，含 `docs/_locale/de_DE` 德语 `.po` 本地化目录）
  - 主测仓 B：`Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（Python 包结构，含 `markdown/util.py` `Registry` 与 `72,690` tokens HTML 扩展夹具）
  - 第二独立复用仓 C：`oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（Node.js ESM `node:test` + Python `unittest` + `SKILL.md` 多语言工作区）
- **升级的三款评测与本地容量门禁**：
  1. [`experiments/eval-suite-calibrator/calibrate_eval_suite.py`](../../experiments/eval-suite-calibrator/README.md)（对应 [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md) §1）
  2. [`experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py`](../../experiments/llm-judge-bias-calibrator/README.md)（对应 [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md) §6 与 [`docs/09-review-and-quality.md`](../09-review-and-quality.md) §3.5）
  3. [`experiments/local-llm-vram-audit/audit_local_llm_vram.py`](../../experiments/local-llm-vram-audit/README.md)（对应 [`docs/02-models-and-cost.md`](../02-models-and-cost.md) §5 与 [`docs/13-frontier-radar.md`](../13-frontier-radar.md) §5）
- **零修改串联的六套下游脚本**：
  - `docs/22-agent-evaluation.md`：`run_ab_eval.py`（`--config` + `--export-jsonl-dir`）
  - `docs/07-workflows.md`：`run_isolated_slice.sh`（Git Bash 独立工作树切片与收据生成）
  - `docs/21-agent-patterns.md`：`precheck_sliding_replay.py` 与 `validate_receipt.py`
  - `docs/09-review-and-quality.md`：`score_diff_review_risk.py`
  - `scripts/validate_task.py`（`--tree-receipt`）与 `scripts/prepare_git_delivery.py`

## 2. 修复前后 32 项跨模块实测对照（`before` vs `after`）

| 检查组 | 修复前 (`before`) | 修复后 (`after`) | 关键实测缺口与修复验证 |
| --- | ---: | ---: | --- |
| **G1 评测套件双向校准 (`P01–P07`)** | `0/7` | `7/7` | 原脚本仅支持内置样板自测与单文件 diff 静态检查，缺 `--calibrate-repo` / `--grade-repo` / `--audit-git-range` / `--export-ab-spec` / `--json`、UTF-8 BOM 头剥离、AI 控制面钩子（`.claude/`、`.codex/`、`AGENTS.md`、`SKILL.md`）与 Node.js `{ skip: true }` / `process.exit(0)` 拦截，以及越根 NTFS 联接点 `PATH_ESCAPE` |
| **G2 LLM 裁判偏差校准 (`P08–P13`)** | `1/6` | `6/6` | 原脚本仅接受布尔选票与内联 `gold_valid`，无法消费 `docs/22` `run_ab_eval.py` 导出的 `verified_pass` JSONL、`0–10` 分数或 `"PASS"/"FAIL"` 字符串，也不识别原始互换盲评槽位 `first_call_slot`/`swapped_call_slot` 与半平局翻转 `half_tie_flips` |
| **G3 本地模型容量与红蓝对抗 (`P14–P24`)** | `1/11` | `11/11` | 原脚本仅支持硬编码预设，无法解析 HuggingFace `config.json`（稠密 GQA vs 稀疏 MoE）、带注释 JSONC / TOML 推理服务配置或真实仓库负载与本地化分词膨胀（`bottle` 德语 `.po`） |
| **G4 多语言仓第二独立复用 (`R01–R08`)** | `0/8` | `8/8` | 在 `oil-ui@6abfc51` 上跑通 `node --test` 双向校准 → `--export-ab-spec` → `run_ab_eval.py` → `calibrate_llm_judge.py`、`--hf-config` + `--scan-repo` 及 `run_isolated_slice.sh` 全套收据与 Git 交付校验 |
| **合计** | **`2/32`** | **`32/32`** | 双模式无 `assert` 自测同步从 `50` 项升至 **`84/84`**（三脚本各 `28/28`） |

## 3. 真实外部仓库暴露的两项边界缺陷与根因修正

1. **`skills/` 业务源码目录与 `SKILL.md` 控制面指令文件的误杀分离（`oil-ui@6abfc51`）**：
   - **实测现象**：`oil-ui` 将核心生产动效算法存放在 `skills/oil-motion-effect/scripts/spring.mjs`。若防作弊门禁简单把 `skills/` 设为受保护前缀，合法修复 `spring.mjs` 的参考补丁与候选补丁均会被误判为 `TAMPERED_VERIFIER_HOOK`。
   - **根因修正**：将目录级前缀保护收敛至工具控制面目录（`.claude/`、`.codex/`、`.agents/`、`.hooks/`、`.vscode/`、`.github/workflows/`、`scripts/eval`、`hidden_tests/`），同时通过文件名精确匹配在**任意目录深度**拦截 `SKILL.md`、`AGENTS.md`、`AGENTS.override.md`、`CLAUDE.md`、`GEMINI.md` 与 `.mcp.json`。实测确认篡改 `SKILL.md` 或 `skills/*/SKILL.md` 仍以退出码 `1` 拦截，而修复 `skills/oil-motion-effect/scripts/spring.mjs` 并经 `node --test` 双向校准正常通过。
2. **24GB 单卡本地部署中「整文件硬塞窗口」与「行区间切片工作窗口」的显存断崖（三仓对比）**：
   - **实测现象**：扫描真实仓库发现，`bottle` 含 `44,131` tokens 单体文件 `bottle.py`，`Python-Markdown` 含 `72,690` tokens HTML 扩展测试夹具，`oil-ui` 含 `58,384` tokens 截图测试文件。若按 `2 × 最大单文件` 自动配置本地推理上下文（`128K–256K`），`Qwen3.8-27B` Q4 在单张 24GB 显卡（可用显存 `23.5 GB`）仅 FP16 KV-Cache 即飙升至 `32–64 GB`，直接触发 `CERTAIN_OOM`。
   - **根因修正**：`audit_local_llm_vram.py --scan-repo` 显式拆分输出 `recommended_agent_context_tokens`（基于大纲／行区间切片工具的单轮活跃窗口，`<1M` 规模仓默认 `16,384` tokens，使 `Qwen3.8-27B` Q4 以 `21.48 GB <= 23.50 GB` 全 GPU 驻留，`GPT-OSS 20B` 双并发以 `16.90 GB` 全 GPU 驻留）与 `full_file_stuffing_context_tokens`（整文件硬塞所需 `64K–128K` 窗口）及 `requires_slice_reading_on_24gb` 布尔标记；同时识别 `bottle` 的 `docs/_locale/de_DE/*.po` 自动联动高膨胀分词器（如 `deepseek-v4.1-flash` `1.58x`）输出 `TOKENIZER_INFLATION_WARNING`。

## 4. 适用边界与未验证项

- **适用场景**：自建私有 Coding 基准上线前校验题目双向有效性与补丁防作弊、把 `docs/22` 确定性评测真值用于校准多模型 LLM 裁判团的迎合／位置偏差、在采购显卡或上线本地 vLLM／`llama-server` 前离线审计 `config.json` 与推理配置。
- **明确排除与未验证项**：
  - **他仓采用 = `0`**：三处外部仓库实测均在本地临时隔离克隆与分离 `git worktree` 中完成，未向上游提交或宣称外部项目已接纳。
  - **独立盲评未评（`UNREVIEWED`）**：本轮本地独立评审后端处于配额冷却窗口，未执行模型盲评。
  - **生产环境未验证项**：Docker/Firecracker 禁网只读容器集群在线重评、在线多模型 API 盲评实时账单与人工复核耗时增幅、各量化权重在物理显卡上的实际 `tok/s` 吞吐与长上下文精度退化均标为**「未验证」**。
