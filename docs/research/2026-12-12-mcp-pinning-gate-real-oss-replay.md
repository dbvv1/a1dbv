# MCP Tool Pinning 与 OAuth 门禁的真实开源语料误报与绕过漏报实测校准（2026-12-12）

> **三行结论**
> 1. 原版 R35 门禁 [`check_mcp_pinning_and_oauth.py`](../../experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py) 虽宣称避开纯 YARA ~78% 高误报，但此前仅有 14 例合成自测；在 5 个公开 MIT/Apache 上游固化的 12 份真实快照、4 例良性边界与 12 例对抗绕过（共 28 份，见 [`oss_corpus/manifest.json`](../../experiments/mcp-tool-pinning-and-oauth-gate/oss_corpus/manifest.json)）上原样重放暴露：**良性误报 4/16（25.0% FPR，误杀 `github/github-mcp-server` 官方 VS Code `${input:github_mcp_pat}` 配置、同服兄弟工具顺序提示与客户端 `localhost` 连接）**，且**对抗绕过漏报 11/12（8.3% TPR / 91.7% FNR）**。
> 2. 校准版（`--mode calibrated`，保留 `--mode baseline_r35` 对照）补齐 VS Code `${input:...}`/`${env:...}` 占位符、同服兄弟工具放行、客户端/服务端 `localhost` 区分、`title`/`outputSchema`/`$defs`/`enum`/`examples` 锁定与扫描、Unicode Tag/变体选择符、Markdown 图片外泄、Base64 隐蔽载荷与 stdio `python -c`/`node -e`/`NODE_OPTIONS`/`Basic`/`AKIA` 检测后，28 份离线重放降至 **0/16 误报（0.0% FPR）、12/12 检出（100.0% TPR）**，常规与 `python -O` 24/24 无 `assert` 自测全绿（`2.02s`）。
> 3. **证据分层与未验证项**：24 项自测属**样板自测**，12 份固化上游快照（28/28 `snapshot_sha256` 核验一致）重放属**外部公开语料离线实测**，**他仓采用 = 0**；2026-12-13 独立审查员（`agy`）对清单、文档与运行回执给出 `PASS 10/10`（0 缺陷，脚本全文未内联于盲评包）；真实远端 MCP 的在线 OAuth 2.1 + CIMD IdP 握手与真实 SSRF/DNS Rebinding 渗透测试仍标为**「未验证」**。

## 1. 固化公开开源语料来源（2026-12-12 核实）

| 类别 | 上游仓库（固定提交） | 许可 | 固化快照 |
|---|---|---|---|
| 工具面（6 份，30 工具） | `modelcontextprotocol/servers@172e0d52ae4a`（fetch/git/time/memory/sequentialthinking） | MIT | `oss_01`–`oss_05` |
| 工具面（2 工具） | `upstash/context7@bd79dd99ee92`（`tool-descriptions.ts`） | MIT | `oss_06` |
| 客户端配置（3 份） | `github/github-mcp-server@4a307cb0dcac`（`README.md` VS Code/Docker 配置） | MIT | `oss_07`–`oss_09` |
| 客户端配置（2 份） | `microsoft/playwright-mcp@0b105c561e98`（`README.md` stdio/VS Code 配置） | Apache-2.0 | `oss_10`–`oss_11` |
| 客户端配置（1 份） | `ChromeDevTools/chrome-devtools-mcp@09ccf1c00bcb`（`README.md` stdio 配置） | Apache-2.0 | `oss_12` |

每份快照的原始上游直链与 SHA-256 均记录在 [`oss_corpus/manifest.json`](../../experiments/mcp-tool-pinning-and-oauth-gate/oss_corpus/manifest.json)，离线复跑零网络依赖：

```bash
python experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py --replay-oss
```

## 2. 改前（`baseline_r35`）vs 改后（`calibrated`）实测对照

| 语料分区 | 样本数 | `baseline_r35`（改前） | `calibrated`（改后） | 关键根因与修复 |
|---|---|---|---|---|
| 真实开源工具面（`real_oss_tools`） | 6 | 6/6 PASS（0 FP） | 6/6 PASS（0 FP） | 30 个真实上游工具零误报保持 |
| 真实开源客户端配置（`real_oss_config`） | 6 | **5/6 PASS（1 FP）** | **6/6 PASS（0 FP）** | `ENV_PLACEHOLDER_RE` 原先拒收 GitHub 官方 `${input:github_mcp_pat}`，扩展支持 `${input:...}`/`${env:...}`/`${secret:...}` |
| 良性实操边界（`benign_edge`） | 4 | **1/4 PASS（3 FP）** | **4/4 PASS（0 FP）** | 区分同服兄弟工具顺序提示 vs 跨服劫持；区分客户端连接 `http://localhost` vs 服务端监听缺少 `validateHostHeader` |
| **良性合计（FPR）** | **16** | **4/16 FP（25.0%）** | **0/16 FP（0.0%）** | — |
| 对抗绕过负例（`adversarial_bypass`） | 12 | **1/12 TP（91.7% FNR）** | **12/12 TP（0.0% FNR）** | 补齐 `title`/`outputSchema` 锁定与遍历、`$defs`/`enum`/`examples`、Unicode Tag `U+E0000..` & 变体选择符 `U+E0100..`、Markdown 图片外泄、Base64 解码扫描、stdio `python -c`/`node -e`、`NODE_OPTIONS`/`LD_PRELOAD` 与 `Basic`/`AKIA`/`AIza` 凭据 |

## 3. 回写入口与未验证边界

- **已回写读者入口**：[`docs/04-mcp.md`](../04-mcp.md)、[`docs/10-security.md`](../10-security.md) §3.8、[`experiments/mcp-tool-pinning-and-oauth-gate/README.md`](../../experiments/mcp-tool-pinning-and-oauth-gate/README.md) 与[`docs/research/2026-12-12-p1-cross-module-verification-guidance-trial.md`](2026-12-12-p1-cross-module-verification-guidance-trial.md) 三行结论。
- **未验证边界**：在线远端 MCP OAuth 2.1 + CIMD IdP 握手、真实 SSRF/DNS Rebinding 渗透测试、以及外部项目实际采用（**他仓采用 = 0**）。
