# AI 代码 CWE Diff 安全门禁的真实开源源码误报与多行污点漏报实测校准（2026-12-12）

> **结论 1**：在 20 个真实开源生产源码文件（16,985 行，覆盖 Flask/Requests/HTTPX/Click/Werkzeug/urllib3/Express/Axios/Koa/ETag）上，R36 基线默认 `HIGH` 阻断误报率为 **`0/20 (0.00%)`**，但若开启 `--fail-on-medium` 会触发 **7 条 `MEDIUM` 告警（5/20 文件，其中 6/7 为 `CWE-327` MD5/SHA1，含 `jshttp/etag` 非加密 ETag 误报）**。
> **结论 2**：R36 基线真正的致命短板在**多行变量中转漏报**——在覆盖 6 类 CWE 的 12 例两行拼接/赋值正例集（如 `sql = f"SELECT ... {uid}"; cursor.execute(sql)`）上，基线仅检出 **5/12（TPR `41.7%`，FNR `58.3%`）**；引入同函数/文件内轻量变量追踪与非安全上下文校准后，检出率升至 **`12/12 (100.0% TPR, 0.0% FNR)`**，非安全误报对照从 `3/3` 降至 **`0/3`**，且完整保留真实安全上下文 `MEDIUM` 复核提示。
> **结论 3**：轻量 AST Diff 门禁适合 PR 秒级前置阻断（`HIGH` 阻断 + `MEDIUM` 提示），**跨函数/跨文件数据流污点追踪仍必须叠加 Semgrep（PR 级）与 CodeQL（夜间/发布级）**；跨文件污点、商业 SAST/DAST 与独立第三方模型盲评在当前环境中标为**「未验证」/「未评」**。

---

## 1. 背景与待核验问题

R36 交付的 [`check_ai_cwe_diff_gate.py`](../../experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py) 最初仅用 14 例合成单行片段自证，未在真实开源生产代码上量化误报率（FPR），也未检验 AI 编码最常见的「两行变量中转拼接」漏报率（FNR）。同时，SAST 社区一手实证显示：

- **Bandit B324 与非加密哈希噪音**：[Bandit B324 官方文档](https://bandit.readthedocs.io/en/latest/plugins/b324_hashlib.html)与 [Wazuh #33267（2025-11-24）](https://github.com/wazuh/wazuh/issues/33267) 指出，所有未显式传 `usedforsecurity=False` 的 `md5()`/`sha1()` 都会被标为告警，真实生产仓的缓存键、确定性主键与 HTTP ETag 常被迫大量加 `# nosec` 豁免。
- **Semgrep CE 单文件/同函数污点边界**：[Semgrep Taint Mode 官方文档](https://docs.semgrep.dev/writing-rules/data-flow/taint-mode/overview)与 [DeepSemgrep 说明](https://semgrep.dev/blog/2022/introducing-deepsemgrep/) 明确开源版 `mode: taint` 仅追踪**单函数内** source-to-sink 数据流，跨文件污点需要 Semgrep Pro 或 CodeQL。
- **PR 秒级门禁 vs 深度全仓污点分层**：[AppSec Santa（2026-06-10）](https://appsecsanta.com/sast-tools/semgrep-vs-codeql) 对比指出，Semgrep CI 中位扫描耗时约 **10 秒（~150MB 内存）** 适合 PR 实时拦截，而 CodeQL 建库需数分钟至 30+ 分钟（~450MB 内存）但具备更深跨文件污点分析与更低 FPR，生产最佳实践为「PR 跑轻量 Diff/Semgrep + 夜间/发布跑 CodeQL」。

---

## 2. 真实开源生产语料与多行漏洞测试集

本轮拉取并固化了 **20 个真实开源生产源码文件**（12 个 Python + 8 个 JS，共 **16,985 行**，均为 BSD-3-Clause / Apache-2.0 / MIT 许可），连同 **3 例社区高频非安全误报对照**与 **12 例覆盖 6 类 CWE 的两行变量中转正例**，写入离线可复跑清单 [`public_oss_corpus/oss_cwe_manifest.json`](../../experiments/ai-code-cwe-security-gate/public_oss_corpus/oss_cwe_manifest.json)（含完整上游 raw URL 与 SHA-256）：

| 类别 | 仓与文件示例 | 规模 | 用途 |
| --- | --- | --- | --- |
| 真实 Python 生产源码 | `pallets/flask`（`app.py`/`helpers.py`/`sessions.py`）、`psf/requests`（`auth.py`/`sessions.py`/`utils.py`）、`encode/httpx`（`_auth.py`/`_client.py`）、`pallets/click`（`core.py`/`utils.py`）、`pallets/werkzeug`（`http.py`）、`urllib3/urllib3`（`ssl_.py`） | 12 文件 / 13,200 行 | 测真实生产 FPR 与 `MEDIUM` 告警归因 |
| 真实 JS 生产源码 | `expressjs/express`（`application.js`/`response.js`/`request.js`/`utils.js`）、`axios/axios`（`http.js`/`Axios.js`）、`koajs/koa`（`request.js`）、`jshttp/etag`（`index.js`） | 8 文件 / 3,785 行 | 测真实生产 FPR 与非加密 ETag 哈希误报 |
| 非安全误报对照（FP Controls） | 非 SQL `df.query(f"age > {n}")`、非加密 `build_cache_key_checksum` MD5、`entitytag` SHA1 | 3 例 | 检验校准后是否消除经典社区误报 |
| 多行变量中转正例（Multi-Line Positives） | Python 6 类 CWE + JS 6 类 CWE，全部采用两行先赋值后传入 Sink 的写法 | 12 例 | 量化单行规则的真实漏报率（FNR） |

---

## 3. Before (`baseline_r36`) vs After (`calibrated`) 实测结果

在本地离线执行 `python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py replay-oss`，实测对比如下：

| 评估维度 | R36 基线 (`baseline_r36`) | 校准版 (`calibrated`) | 变化与工程解读 |
| --- | --- | --- | --- |
| 真实 OSS 20 文件 `HIGH` 阻断误报 | **0 条 / 0 文件 (0.00%)** | **0 条 / 0 文件 (0.00%)** | 默认 `HIGH`-only 阻断策略在 16,985 行真实生产代码上零误杀 |
| 真实 OSS 20 文件 `MEDIUM` 告警 | **7 条 / 5 文件 (25.0%)** | **6 条 / 4 文件 (20.0%)** | 消除 `jshttp/etag/index.js:L47` 非加密 ETag 误报；保留 6 条真实安全上下文人工复核提示 |
| 非安全误报对照（FP Controls） | **3/3 误报 (100%)** | **0/3 误报 (0.0%)** | 消除 Pandas `df.query()`、`cache_key_checksum` MD5 与 `entitytag` SHA1 误报 |
| 两行变量中转正例检出（TPR / FNR） | **5/12（TPR `41.7%`，FNR `58.3%`）** | **12/12（TPR `100.0%`，FNR `0.0%`）** | 补齐 Python AST 作用域变量追踪与 JS 轻量变量追踪，堵住 7 类两行绕过 |

### 3.1 真实 OSS 7 条基线 `MEDIUM` 告警逐条归因

1. **`jshttp/etag/index.js:L47`**（`CWE-327/MEDIUM`）：`crypto.createHash('sha1')` 用于 HTTP ETag 缓存实体标签——**纯非加密误报**，校准后已自动放行。
2. **`psf/requests/src/requests/auth.py:L148, L156, L205`**（3 条 `CWE-327/MEDIUM`）与 **`encode/httpx/httpx/_auth.py:L309`**（1 条 `CWE-327/MEDIUM`）：RFC 2617/7616 HTTP Digest 认证协议兼容与 `cnonce` 生成——**属于安全协议上下文**，校准版刻意保留为 `MEDIUM` 人工复核提示（不阻断，提示团队确认协议兼容边界）。
3. **`pallets/flask/src/flask/sessions.py:L295`**（`CWE-327/MEDIUM`）：`itsdangerous` 向后兼容默认 `hashlib.sha1`——**旧版加密兼容默认**，保留为 `MEDIUM` 提示。
4. **`pallets/flask/src/flask/app.py:L875`**（`CWE-117/MEDIUM`）：`self.logger.error(f"Exception on {request.path} [{request.method}]", ...)`——**低风险真实 CWE-117 复核项**（URL 解码路径未显式去换行），保留为 `MEDIUM` 提示。

### 3.2 基线漏报的 7 类两行变量中转（已全部补齐）

基线 R36 仅检查 Sink 调用实参本身，因此漏报了以下 7 例：
- Python：`py_cwe89_indirection`（`sql = f"SELECT ... {user_id}"; cursor.execute(sql)`）、`py_cwe327_indirection`（`algo = "md5"; hashlib.new(algo, ...)`）、`py_cwe117_indirection`（`msg = f"Login failed for {username}"; logging.warning(msg)`）。
- JS/TS：`js_cwe89_indirection`（`const query = ...; db.query(query)`）、`js_cwe78_indirection`（`const cmd = ...; exec(cmd)`）、`js_cwe327_indirection`（`const alg = "sha1"; crypto.createHash(alg)`）、`js_cwe117_indirection`（`const entry = ...; console.warn(entry)`）。

---

## 4. 适用边界与「未验证 / 未评」清单

- **谁适合用本轻量 AST Diff 门禁**：个人开发者与中小团队在本地提交钩子或 PR CI 中做**零依赖秒级前置阻断**（默认仅 `HIGH` 阻断、`MEDIUM` 人工复核），快速拦截 AI 生成代码的单行与同函数两行高危模式。
- **何时必须升级 Semgrep / Bandit / CodeQL**：当代码库存在跨函数辅助构造器、ORM/路由框架隐式污点流、多语言合规审计需求，或需要污点净化器（sanitizer）语义建模时，必须按「PR 跑 Semgrep CE + 夜间/发布跑 CodeQL」分层部署。
- **明确标为「未验证」/「未评」**：
  - 跨函数/跨文件污点追踪与框架级 ORM/模板引擎污点流：**未验证**；
  - 商业 SAST（Semgrep Pro / Veracode / Snyk）与动态 DAST 在真实企业仓的 ROI 与误报率：**未验证**；
  - 独立第三方模型盲评（因本地盲评后端额度受限）：**未评**。

---

## 5. 本地复验命令

```bash
python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py --selftest
python -O experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py --selftest
python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py replay-oss
python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py --demo-synthetic
```
