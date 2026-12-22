# `09-review-and-quality.md` 评审风险分流脚本（`score_diff_review_risk.py`）跨仓实测

> **结论**：原样提取 [docs/09-review-and-quality.md](../09-review-and-quality.md)（L478–524）的 `score_diff_review_risk.py` 在原生 Windows（Python `3.13.5`、Git `2.56.0.windows.1`）跨 **`pallets/click`**（Python）与 **`ai/nanoid`**（JavaScript）两座外部公开仓实测 6 类真实评审场景，旧版在两仓均 **`0/6`**（3 类高风险漏报静默降级为 `STANDARD_RECEIPT_REVIEW`，3 类良性改动误报为 `HIGH_HUMAN_SCRUTINY`）。
> **修复**：已将多行 `except`/`catch` 吞错扫描、重命名感知旧测试追踪（`git diff --name-status -M`）、路径边界测试文件识别、大驼峰敏感路径匹配、多参数透传（如 `--cached -- <path>`）、`core.quotepath=false` UTF-8 读取与 Markdown 文档豁免写回 `docs/09-review-and-quality.md`，两仓复验均 **`6/6`** 通过且单次耗时保持 `0.24–0.27s`。
> **验证口径**：本记录属于**外部公开仓隔离副本实测**（零新增合成检查器）；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 环境与受测对象

- **日期与环境**：2026-12-12，原生 Windows，Git `2.56.0.windows.1`，Python `3.13.5`。
- **实际读者入口**：[docs/09-review-and-quality.md](../09-review-and-quality.md)（§3.3 `score_diff_review_risk.py`）。
- **两座跨生态外部公开仓**（独立浅克隆至系统临时目录，测完即清，零污染本仓）：
  1. **主仓（Python）**：`pallets/click`（基线 `656c391b60`，含真实生产模块 `src/click/testing.py` 与 `tests/test_*.py`）。
  2. **边界仓（JavaScript / Node）**：`ai/nanoid`（基线 `ca08cb09b1`，含 `index.js`、`url-alphabet/index.js` 与 `test/*.test.js`）。

## 2. 修改前 vs 修改后 6 场景实测对照

| 场景 | 预期等级 | `pallets/click` 修改前 | `pallets/click` 修改后 | `ai/nanoid` 修改前 | `ai/nanoid` 修改后 |
|---|---|---|---|---|---|
| **S1 多行静默吞异常**（`except Exception:\n    pass` / `catch (e) {\n}`） | `HIGH_HUMAN_SCRUTINY` | 漏报 `STANDARD`（`0.275s`） | 检出 **`HIGH`**（`0.252s`） | 漏报 `STANDARD`（`0.243s`） | 检出 **`HIGH`**（`0.264s`） |
| **S2 含 `test` 子串的生产文件**（`src/click/testing.py` / `latest.js`） | `STANDARD_RECEIPT_REVIEW` | 误报 **`HIGH`**（`0.249s`） | 放行 **`STANDARD`**（`0.266s`） | 误报 **`HIGH`**（`0.245s`） | 放行 **`STANDARD`**（`0.246s`） |
| **S3 `git mv` 重命名旧测试**（`R100` 移出测试目录） | `HIGH_HUMAN_SCRUTINY` | 绕过 `STANDARD`（`0.268s`） | 拦截 **`HIGH`**（`0.237s`） | 绕过 `STANDARD`（`0.250s`） | 拦截 **`HIGH`**（`0.242s`） |
| **S4 暂存区多参数过滤**（`--cached -- <clean_file>`） | `STANDARD_RECEIPT_REVIEW` | 丢弃路径参数误报 **`HIGH`**（`0.248s`） | 放行 **`STANDARD`**（`0.249s`） | 丢弃路径参数误报 **`HIGH`**（`0.253s`） | 放行 **`STANDARD`**（`0.244s`） |
| **S5 Markdown 文档提及抑制词 + 中文文件名**（`评审说明_中文.md`） | `STANDARD_RECEIPT_REVIEW` | 误报 **`HIGH`**（`0.265s`） | 放行 **`STANDARD`**（`0.250s`） | 误报 **`HIGH`**（`0.247s`） | 放行 **`STANDARD`**（`0.252s`） |
| **S6 大驼峰敏感路径**（`AuthPolicy.py` / `SecurityConfig.js`） | `HIGH_HUMAN_SCRUTINY` | 漏报 `STANDARD`（`0.257s`） | 拦截 **`HIGH`**（`0.262s`） | 漏报 `STANDARD`（`0.243s`） | 拦截 **`HIGH`**（`0.237s`） |

## 3. 适用边界与未验证项

- **何时用 / 何时不用**：适合无重型 PR 门禁、需亚秒级本地（`--cached`）或 CI 分流的 Python/JS/TS 仓；若团队已部署 Semgrep / CodeQL / Danger，直接复用现有规则，避免双轨告警。
- **已知语法边界**：轻量逐行扫描仅捕获相邻两行组成的 `except ...:\n    pass` / `catch (...) {\n}`；若 `except` 与 `pass` 之间隔着多行注释、或使用 Go/Java/Rust 专属吞错模式（如 `_ = fn()`），需升级 AST 或语言级 linter。此外，通过正则局部大小写隔离（`(?i:auth|...)(?:/|_|\.|-|[A-Z]|$)`）可避免把 `author.py` 误判为鉴权路径。
- **未验证项**：未在真实团队 PR 队列中长期采集人工复核耗时与采纳率；未在 macOS/Linux 上复跑新版脚本；独立盲评后端额度冷却中（**未评**）；**他仓采用 = 0**。
