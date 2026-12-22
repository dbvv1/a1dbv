# 2026-12-12 核查记录：本地与自托管开源 Coding 模型（存储权重、KV-Cache、许可与分词税）

> 核查日期：2026-12-12｜范围：2026-11/12 开源权重 Coding 模型一手规格、显存／KV-Cache 容量边界、Checkpoint 级商业许可门槛与跨分词器 token 膨胀实测。  
> **未验证边界**：本仓未下载数十至数百 GB 量化权重在本机实跑推理；**本机实跑量化权重吞吐（tok/s）、实际显存峰值与真实仓库编码任务通过率均标为「未验证」**，且不对未同题、同 harness、同预算配对的模型做胜负结论。

## 1. 一手来源与口径核对

| 来源 | 发布／核对日期 | 口径与样本 | 偏差与边界 | 链接 |
| :--- | :--- | :--- | :--- | :--- |
| Wavect《Open-Weight LLMs 2026: DeepSeek, Qwen, Kimi, GLM, Llama and Muse》 | 2026-12-05 复核 | 汇总 8 个主流开源权重家族的最新 Checkpoint 参数、上下文、许可条款，并在 Apple M3 Pro 上离线实测 7 个官方分词器对同段英／德／西／中／Python／JSON 的 token 计数 | 明确声明仅分词计数为作者实测，未做跨模型质量基准；单篇 115 词样本不等同完整语料 | [wavect.io](https://wavect.io/blog/open-weight-llm-comparison-2026/) |
| BenchLM《Best Local LLMs (December 2026): Benchmarks, Memory & Workload》 | 2026-12-11 刷新 | 源码核对 3 个本地主力候选（`Qwen3.6-27B`、`GPT-OSS 20B`、`Gemma 4 12B`）的官方模型卡显存声明、硬件分档（8–16GB / 24GB / Apple Silicon / 多卡）与 4 步淘汰流程 | 榜单分数为公开综合投影，**不代表本地量化后的编码质量与本机吞吐** | [benchlm.ai](https://benchlm.ai/best/local-llm) |
| `Qwen4-35B-A3B` 实测张量拆分与托管规格 | 2026-12-03 发布 / 12-04 报道 | 披露 `Qwen4-35B-A3B` 的 BF16 实测总权重 `113.6 GB`（`56.8B` 存储参数：35B MoE + 20B n-gram 嵌入 + 2B MTP），NVFP4(W4A4)+FP8 PLE 混合量化后仍需 `46.9 GB`（2.4× 而非 4×） | 量化张量测量来自社区 ModelOpt 构建；官方完整 1M/262K 推理表现仍须在目标运行时实测 | [Hugging Face](https://huggingface.co/Jackrong/Qwen4-35B-A3B-NVFP4) · [GraphN](https://graphn.ai/blog/qwen4-35b-a3b-api-graphn) |

## 2. 陷阱一：激活参数 ≠ 总存储权重，标称上下文 ≠ 单卡可跑 KV-Cache

开发者评估本地／自托管 Coding 模型时最常踩的两个显存错觉：

1. **MoE「小激活、大存储」陷阱**：
   - **`Qwen4-35B-A3B`（2026-12-03，Apache 2.0）**：每 token 仅激活 **3B** 参数、MoE 主体 35B，但额外携带 **20B n-gram (PLE) 嵌入表** 与 **2B 多 token 预测（MTP）模块**，Hugging Face 实际存储参数为 **`56.8B`**，BF16 原始体积 **`113.6 GB`**。即便采用 NVIDIA ModelOpt 混合量化（40×256 专家 FFN 压至 NVFP4 `19.7 GB`、PLE 嵌入压至 FP8 `20.5 GB`、注意力／共享专家／LM Head 保留 BF16 `6.6 GB`），总权重仍达 **`46.9 GB`**（压缩比仅 **`2.4×`**，而非按 4-bit 粗算的 4×）。**单张 24GB 显卡无法全 GPU 驻留**，至少需 80GB 单卡或跨卡张量并行。
   - **集群级 MoE 同样受总存储权重约束**：`DeepSeek V4.1 Flash-1017`（763B）、`GLM-5.3`（753B）、`Hy4` 正式版（770B 总 / 49B 激活）、`Kimi K3.1 Pro`（2.8T 总 / 104B 激活）、`Qwen3.8-2.4T-A95B`（2.4T 总 / 95B 激活）均属多卡集群级，不能按激活参数折算工作站显存。
2. **「4-bit 裸权重 = 运行内存」与满上下文 KV-Cache 悬崖**：
   - BenchLM 指出：`27B` 模型按 4-bit 粗算的裸语言权重为 `13.5 GB`，但它**漏算了量化元数据、未量化张量、视觉编码器、运行时缓冲、KV-Cache、并发槽位与操作系统常驻内存**。
   - `Qwen3.6-27B` / `Qwen3.8-27B` 虽标称 `262,144` 原生上下文，但 Qwen 官方满上下文部署示例采用 **8 卡张量并行**，并在 OOM 时建议缩减上下文。
   - **并发槽位放大 KV-Cache**：`llama.cpp` / `vLLM` / `Ollama` 在多并发请求下按并发度线性放大 KV-Cache；且 Wavect 在 `Muse Glimmer-30B`（29.6B 稠密，Apache 2.0）指南中提醒，若上下文被静默切分到多个 parallel slots，超长生成会无报错截断并返回空答或错答。
   - **Apple Silicon 统一内存陷阱**：统一内存由 GPU、CPU、macOS 与前台应用共享，不可按物理总容量 100% 计入可用显存，必须预留系统与编辑器余量（通常至少 20% 或 6–8 GB），并把 CPU offload 显式计为降速配置而非免费容量。

## 3. 陷阱二：Checkpoint 级商业许可断崖与跨分词器 43% 膨胀税

### 3.1 同家族不同 Checkpoint 的许可差异（2026-12-05 核对）

| 家族／代表 Checkpoint | 规模与上下文 | 许可条款 | 关键商业／地域门槛 |
| :--- | :--- | :--- | :--- |
| **`Qwen3.8-27B` / `Qwen4-35B-A3B`** | 27B 稠密（262K）／56.8B 存储·3B 激活（1M） | **Apache 2.0** | 标准宽松开源许可；注意同家族 `Qwen3.8-2.4T-A95B` 改用 `Qwen3.8-Max License`（含大型产品与 MaaS 条款） |
| **`Muse Glimmer-30B`**（Meta） | ~29.6B 稠密 + 视觉编码器（131K+） | **Apache 2.0** | **独立于 Llama 4**，不含欧盟开发者多模态限制 |
| **`GPT-OSS 20B`**（OpenAI） | 21B 总 / 3.6B 激活 MoE（128K，纯文本） | **Apache 2.0** | 官方声明 MXFP4 表示可在 16GB 内运行（仅限该表示，非所有运行时承诺） |
| **`DeepSeek V4.1 Flash-1017`** | 763B（1M） | **MIT** | 标准宽松开源许可（集群级部署） |
| **`Hy4` 正式版 vs Preview**（腾讯） | 770B 总 / 49B 激活（1M） | **Tencent Hy License 1.0**（正式版）／Apache 2.0（仅 Preview） | **Preview 与正式版许可不同**：正式版基于 Apache 2.0 附加商业门槛——12 个月 MaaS 营收 > **US\$50M** 或产品 MAU > **1 亿**须另签书面许可；纯内部使用豁免 |
| **`GLM-5.3`**（智谱） | 753B（1M） | **GLM-5.3 License** | 宽松但**不再标注 MIT**（早期 MIT 说法对当前 Checkpoint 已过期）；`GLM-5.3-Flash`（320B/18B）另为 MIT |
| **`Kimi K3.1 Pro`**（月之暗面） | 2.8T 总 / 104B 激活（1M） | **Kimi K3.1 Pro License** | 对大型 MaaS 与超大规模商业产品设附加条款（合资格内部使用与官方／认证伙伴通道豁免） |
| **`Llama 4 Scout / Maverick`** | 109B/17B（10M）；400B/17B（1M） | **Llama 4 Community License** | 欧盟常驻个人及主营业地在欧盟的企业开发者**无多模态权重许可**（仅终端产品用户豁免） |

### 3.2 跨分词器最高 43% Token 膨胀税（Wavect 2026-12-05 离线实测）

同一份 115 词技术简报（英／德／西／中）＋ 12 行 Python ＋ 单行 JSON，在 7 个官方分词器上的确定性计数：

| 分词器（Checkpoint） | 词表大小 | 英文 | 德文 | 西班牙文 | 中文 | Python | JSON | 德／英倍率 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Muse Glimmer-30B** | 202,048 | 132 | **164** | 162 | 130 | 94 | 52 | `1.24×` |
| **Qwen3.8-27B / Qwen4-35B-A3B** | 248,077 | 132 | 171 | 168 | 125 | 99 | 60 | `1.30×` |
| **GLM-5.3** | 154,856 | 132 | 191 | 191 | 128 | 93 | 53 | `1.45×` |
| **Hy4** | 120,832 | 132 | 207 | 203 | 124 | 95 | 53 | `1.57×` |
| **DeepSeek V4.1 Flash-1017** | 129,280 | 132 | 209 | 197 | 126 | 96 | 55 | `1.58×` |
| **Kimi K3.1 Pro** | 163,584 | 132 | **235** | 229 | 124 | 94 | 52 | `1.78×` |

- **对纯英文／中文／代码**：各家分词差异极小（英文全为 `132`，中文 `124–130`，Python `93–99`，JSON `52–60`），词表最大（Qwen `248K`）并未减少 Python/JSON token。
- **对德／西等非英语欧洲语言**：同一文本在 Kimi K3.1 Pro 上比 Muse Glimmer-30B 多耗 **`43.3%`** token（`235 vs 164`）——托管 API 端直接转化为账单膨胀，自托管端直接转化为 KV-Cache 占用与解码耗时（1M 窗口在 Muse 下装约 490 万德文字符，在 Kimi 下仅约 340 万）。因此**比较成本必须按「每个验收通过任务的总花费」而非单价每百万 token**。

## 4. 离线容量与许可校验器

纯 Python 3 标准库脚本 [`experiments/local-llm-vram-audit/audit_local_llm_vram.py`](../../experiments/local-llm-vram-audit/audit_local_llm_vram.py) 可离线执行：
1. 输入显存（或统一内存）、系统 RAM、量化位数、总存储权重、激活参数、目标上下文、并发度与许可／部署场景，输出三档诊断（`FIT_FULL_GPU` / `NEEDS_CPU_OFFLOAD` / `CERTAIN_OOM`）及许可／分词风险告警；
2. 复现命令：`python experiments/local-llm-vram-audit/audit_local_llm_vram.py --selftest --run-matrix --json-out experiments/local-llm-vram-audit/results.json`（含 12 项确定性自测与 6 档硬件矩阵）。
