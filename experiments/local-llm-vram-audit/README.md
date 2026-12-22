# 本地与自托管开源 Coding 模型显存／KV-Cache／许可离线容量校验器

> 对应文档：`docs/02-models-and-cost.md` §5、`docs/13-frontier-radar.md` §5、`docs/research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md`  
> 运行依赖：纯 Python 3 标准库（含 `tomllib`，零外部包、零联网请求、零 `assert` 语句）

用于把 2026-11/12 开源模型核查（Wavect 2026-12-05、BenchLM 2026-12-11、`Qwen4-35B-A3B` 混合精度张量实测）与真实项目仓库负载结合为本地可重跑的硬件准入与许可合规门禁。

## 快速运行

```bash
# 1. 运行 32 项确定性自测（兼容 python -O 与单文档 --json 输出）+ 生成 10 场景硬件与分词器膨胀矩阵
python -B -O experiments/local-llm-vram-audit/audit_local_llm_vram.py \
  --selftest --run-matrix \
  --json-out experiments/local-llm-vram-audit/results.json

# 2. 直接解析 HuggingFace config.json（自动区分稠密 GQA 与稀疏 MoE 存储/激活参数及视觉开销）
python -B experiments/local-llm-vram-audit/audit_local_llm_vram.py \
  --hf-config path/to/config.json --vram-gb 24 --ram-gb 64 --context 32768 --json

# 3. 审计本地推理服务配置（支持 UTF-8 BOM 的 vLLM / llama-server JSON、JSONC 或 TOML）
python -B experiments/local-llm-vram-audit/audit_local_llm_vram.py \
  --serving-config path/to/local_serving.toml --json

# 4. 扫描真实代码仓库：对比切片工作窗口（16K）与整文件硬塞窗口，自动检测德/西语分词膨胀与越根软链
python -B experiments/local-llm-vram-audit/audit_local_llm_vram.py \
  --scan-repo path/to/repo --preset qwen3.8-27b --vram-gb 24 --concurrency 1 --json
```

## 核心能力说明

1. **三档容量结论**：`FIT_FULL_GPU`（权重＋KV-Cache＋视觉开销＋运行时缓冲全部驻留可用显存，Apple Silicon 统一内存自动预留系统内存）、`NEEDS_CPU_OFFLOAD`（需借宿主内存卸载降速运行）、`CERTAIN_OOM`（超出显存与可卸载内存总和，门禁返回退出码 `1`）。
2. **真实配置与仓库扫描**：
   - `--hf-config`：直接从 `config.json`（含多模态 `text_config`/`vision_config`）推导总存储参数、单 token 激活参数与每层 KV 几何尺寸；
   - `--serving-config`：审计 `.json`/`.jsonc`/`.toml` 中的 `max_model_len`/`context_tokens` 与 `max_num_seqs`/`concurrency` 是否在目标显卡上触发 KV-Cache 爆显存；
   - `--scan-repo [--scope <subpkg>]`：自动剔除 `pnpm-lock.yaml` / `package-lock.json` / `*.min.js` 锁文件与历史 `CHANGELOG*.md` 对活跃源码最大 token 的污染，支持 Monorepo 子包 `--scope` 切片核算，区分行区间切片代理窗口（`recommended_agent_context_tokens`）与整文件硬塞窗口（`full_file_stuffing_context_tokens`），自动识别仓库内 `de`/`es` 本地化资源（如 `.po`）联动高膨胀分词告警，并拦截越根符号链接/NTFS 联接点（`PATH_ESCAPE`，退出码 `2`）。
3. **合规与分词告警**：覆盖 `ACTIVE_VS_STORED_WEIGHT_GAP`、Tencent Hy License 1.0（\$50M MaaS / 1 亿 MAU）、Llama 4 欧盟开发者限制、定制许可复核及最高 `+43.3%` 德/西语分词膨胀税。

## 适用边界与证据层级

- **他仓隔离工作树实做**：已在 `bottlepy/bottle@4bf4816`（含 `bottle.py` `44,131` tokens 单体文件与 `docs/_locale/de_DE` 德语本地化分词膨胀联动）、`Python-Markdown/markdown@748c156` 与多语言仓 `oil-oil/oil-ui@6abfc51` 完成隔离工作树实测与交付链校验（详见 [`docs/research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md`](../../docs/research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md)）。
- **本仓确定性自测**：`32/32` 双模式（标准与 `python -O`）通过。
- **他仓采用与未验证边界**：**他仓采用 = `0`**，**独立盲评未评（`UNREVIEWED`）**；**本机实跑各量化权重吞吐（tok/s）、推理引擎运行期显存碎片峰值与真实编码解决率均标为「未验证」**。
