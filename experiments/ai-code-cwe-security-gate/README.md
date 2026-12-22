# AI Code CWE Diff Security Gate（离线 Diff 级安全门禁）

纯 Python 3 标准库实现的离线 Diff 级静态安全门禁，无需网络与第三方依赖，针对 Veracode Fall 2026 与 arXiv:2510.26103 中 AI 生成代码最高频的 **6 类 CWE 漏洞**执行新增行扫描（Python 走 `ast` + 同作用域轻量变量追踪，JS/TS 走注释剥离结构规则 + 轻量变量追踪）：

| CWE | 漏洞类别 | 默认级别 | 拦截模式（已含同函数两行变量中转） | 放行安全写法 |
| --- | --- | --- | --- | --- |
| `CWE-89` | SQL 注入 | `HIGH` | `cursor.execute` / `db.query` 等直接或经局部变量中转拼接 SQL 字符串 | 参数化查询 `?` / `$1` / 占位符；非 SQL `df.query()` |
| `CWE-78` | OS 命令注入 | `HIGH` | `os.system` / `os.popen` / `subprocess.*(..., shell=True)` / `exec` 动态命令或中转变量 | `subprocess.run([...], shell=False)` / `execFile` |
| `CWE-327` | 弱加密算法 | `MEDIUM` / `HIGH` | 安全上下文 `md5`/`sha1`（含 `hashlib.new(algo)`/`createHash(alg)` 变量中转）、`DES`/`RC4`/`ECB` | `usedforsecurity=False`、`sha256`、`AES-GCM`、明确非加密 ETag/校验和上下文 |
| `CWE-80` | 跨站脚本（XSS） | `HIGH` | `innerHTML`/`outerHTML`/`document.write`/`dangerouslySetInnerHTML`/`mark_safe` 动态内容 | 静态字面量或 `DOMPurify.sanitize(...)` |
| `CWE-117` | 日志注入 | `MEDIUM` | `logging.*`/`console.*` 直接或经中转变量拼接未清洗的请求/用户输入 | 静态日志或先做换行转义/净化 |
| `CWE-502` | 不安全反序列化/Eval | `HIGH` | `pickle.loads` / 无 `SafeLoader` 的 `yaml.load` / 动态 `eval`/`exec`/`new Function` | `json.loads` / `yaml.safe_load` / `ast.literal_eval` |

## 真实开源语料与多行污点校准结果（`replay-oss`）

离线语料清单 [`public_oss_corpus/oss_cwe_manifest.json`](public_oss_corpus/oss_cwe_manifest.json) 固化了 20 个真实开源生产源码文件（16,985 行，含上游 raw URL 与 SHA-256）、3 例非安全误报对照与 12 例两行变量中转正例：

- **真实 OSS `HIGH` 阻断误报**：`baseline_r36` `0/20 (0.00%)` → `calibrated` **`0/20 (0.00%)`**
- **真实 OSS `MEDIUM` 提示**：`baseline_r36` `7 条 / 5 文件` → `calibrated` **`6 条 / 4 文件`**（消除 `jshttp/etag` 非加密 ETag 误报，保留 RFC Digest Auth / 旧版 HMAC-SHA1 / Flask 日志复核提示）
- **非安全误报对照（FP Controls）**：`baseline_r36` `3/3` → `calibrated` **`0/3`**
- **两行变量中转检出率（TPR / FNR）**：`baseline_r36` `5/12 (41.7% TPR, 58.3% FNR)` → `calibrated` **`12/12 (100.0% TPR, 0.0% FNR)`**

## 快速运行

```bash
# 1. 运行 22 项内置自测（无 assert，常规与 python -O 均可复验）
python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py --selftest
python -O experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py --selftest

# 2. 离线重放 20 个真实开源文件 + 12 例多行污点 Before vs After 对比
python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py replay-oss

# 3. 跑合成高危 Diff vs 修复 Diff + 目录只读自扫演示
python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py --demo-synthetic

# 4. 扫描真实 git diff（仅检查新增行，支持 --mode calibrated|baseline_r36）
git diff HEAD~1..HEAD > /tmp/pr.diff
python experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py scan-diff /tmp/pr.diff --repo-root . --json
```

## 适用边界

- 默认仅对 `HIGH` 级告警返回退出码 `1`（阻断）；`MEDIUM` 级默认仅作人工复核提示，如需阻断可加 `--fail-on-medium`（不建议在遗留仓无差别开启）。
- 本门禁覆盖单行与同作用域/同文件内两行变量中转；**不做跨函数/跨文件数据流污点追踪**，中大型生产仓应按「PR 跑本脚本或 Semgrep CE + 夜间/发布跑 CodeQL」分层落地。
- 详见 [真实开源源码误报与多行污点漏报实测校准记录](../../docs/research/2026-12-12-cwe-diff-gate-real-oss-replay.md)。
