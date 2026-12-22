# 2026-12-12 实测校准：Slopsquatting 离线依赖门禁在 10 个真实开源仓上的误报率与边界纠偏

1. **真实开源仓暴露 R21 合成门禁 60.0% 仓库级误报率**：将 R21 初版 `check_slopsquatting_gate.py` 原样重放至 10 个真实 Python/JS 生产开源仓（24 个生产源码文件、23,191 行代码 + 10 份清单，含 `pallets/flask`、`psf/requests`、`encode/httpx`、`pallets/click`、`pallets/werkzeug`、`urllib3/urllib3`、`jpadilla/pyjwt`、`expressjs/express`、`axios/axios`、`koajs/koa`）后，**6/10 仓库触发 32 条误报**（`22` 条 `UNLOCKED_NEW_DEPENDENCY` + `10` 条 `UNAUTHORIZED_AUTO_INSTALL`），6 组 PyPI `import≠发行名` 与注释边界对照 **0/6 通过**。
2. **四类真实误报根因校准后误报清零且 100% 检出率不退化**：通过 AST 区分 `if TYPE_CHECKING:` 与可选 `try/except ImportError` 软依赖（含同文件传播）、在 Python/JS 源码中将 `pip install`/`npm install` 误报限定到真实进程执行槽位（`subprocess`/`os.system`/`child_process` 等）、剥离 JS/TS `/*...*/` 与 `//` 注释并识别 `package.json` 自引用、扩充 40+ 条 PyPI `import→发行名` 别名及长度自适应 Levenshtein 阈值后，**10 个真实 OSS 仓误报降至 0/10（0.0%，0 条告警）**、6 组边界对照 **6/6 通过**，同时在 12 例 USENIX Security / R21 AI 幻觉负例集上维持 **12/12（100.0%）检出率**（包括藏入 `try/except ImportError` 的 `huggingface_cli` 仍报 `CRITICAL`）。
3. **离线锁文件门禁与在线 SCA 的明确分工（「未验证」边界）**：离线门禁仅能阻断“未锁定的新依赖 / 跨生态混淆 / 已知投毒指标 / 未授权自动安装”，**不联网验证** PyPI/npm 注册表实时包龄冷却期、维护者接管历史、下载量突增、Sigstore/npm Provenance 验签或 GuardDog/Socket 在线行为分析（上述在线能力均标为 **「未验证」**）；独立外部评审因本地 CLI 配额耗尽标为 **「未评」**。

---

## 一、外部一手资料与反例核查

| 主题 | 一手依据 | 对本门禁校准的直接启示 |
| --- | --- | --- |
| PyPI 发行名 ≠ import 名 | [PyPA Distribution package vs. import package](https://packaging.python.org/en/latest/discussions/distribution-package-vs-import-package/)（2024-12-12）与 [pydevtools 指南](https://pydevtools.com/handbook/explanation/distribution-package-vs-import-package/)（2026-11-30） | PyPI 不强制发行名与 `import` 名一致（如 `PyJWT→jwt`、`attrs→attr`、`dnspython→dns`、`pyOpenSSL→OpenSSL`、`Pillow→PIL`）；仅靠 8 条硬编码别名会在真实 Python 项目大规模误报 |
| Typosquatting 单信号误报与语义幻觉漏检 | [DataDog GuardDog](https://securitylabs.datadoghq.com/articles/guarddog-identify-malicious-pypi-packages/) 与 [IJCA 2026 Slopsquatting-Aware PyPI Detection](https://ijcaonline.org/archives/volume187/number154/alwan-ijca-2026-c5359e5ec96e.pdf) | 统一 Levenshtein `≤ 2` 对短包名（≤4–5 字符）极易产生误报疲劳，且对 LLM 拼接式幻觉包名效果有限；必须以**锁文件/白名单钉死为主**、长度自适应拼写距离为辅 |
| 离线锁文件门禁 vs 在线 SCA | [Socket OSV Glossary](https://socket.dev/glossary/osv)（2026-11-02）与 [Safeguard.sh Open Source SCA Comparison](https://safeguard.sh/resources/blog/open-source-sca-tools-compared-osv-scanner-trivy-grype-dependency-check)（2026-10-18） | OSV-Scanner 可离线比对已知漏洞数据库，但新投毒包往往在发布数小时后才入库；PR 阶段需先靠离线锁文件门禁拦截未经审批的新依赖，审批新包时再走在线 SCA（Socket / GuardDog / OSV-Scanner / Provenance） |

---

## 二、真实开源仓重放语料与校验指纹

离线复验语料固化于 [`experiments/slopsquatting-dep-gate/public_oss_corpus/oss_slopsquatting_manifest.json`](../../experiments/slopsquatting-dep-gate/public_oss_corpus/oss_slopsquatting_manifest.json)（已通过 `scripts/check_public.py` 零告警核查），共含 **10 个主流开源生产仓（24 个源码文件 / 23,191 行 + 10 份清单，每文件均存上游原始 URL 与完整 SHA-256）**、**6 组真实边界 FP 对照**与 **12 例 AI Slopsquatting 负例**。

模拟生产锁仓条件：将各开源仓清单（`pyproject.toml` / `package.json`）声明的直接依赖写入对应 `uv.lock` / `package-lock.json`，再分别用 `baseline_r21` 与 `calibrated` 模式执行 `scan_directory`。

---

## 三、Before / After 实测对照（R21 基线 vs 校准版）

复验命令：

```bash
python experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py \
  --replay-oss experiments/slopsquatting-dep-gate/public_oss_corpus/oss_slopsquatting_manifest.json \
  --json-out experiments/slopsquatting-dep-gate/public_oss_corpus/replay_summary.json
```

| 指标维度 | `baseline_r21`（R21 原版） | `calibrated`（R54 校准默认） | 变化说明 |
| --- | ---: | ---: | --- |
| **10 个真实 OSS 仓误报率（仓库级 FPR）** | **6 / 10（60.0%）** | **0 / 10（0.0%）** | 6 个误报仓全部清零 |
| **10 个真实 OSS 仓原始误报条数** | **32 条**（22 `UNLOCKED` + 10 `AUTO_INSTALL`） | **0 条** | 消除 4 类真实工程噪声 |
| **6 组 PyPI 别名与注释边界对照通过率** | **0 / 6（0.0%）** | **6 / 6（100.0%）** | `pyjwt/attrs/dnspython/pyopenssl`、JSDoc 与报错串全过 |
| **12 例 AI Slopsquatting 负例检出率（TPR）** | **12 / 12（100.0%）** | **12 / 12（100.0%）** | 全 5 类规则零漏检（含 `try/except` 隐藏已知恶意包） |

### 逐仓误报拆解与根因修复

| 开源仓（生态） | `baseline_r21` 误报 | 实测根因 | `calibrated` 纠偏机制 | `calibrated` 结果 |
| --- | ---: | --- | --- | ---: |
| `pallets/flask`（PyPI） | 7 条 `UNLOCKED` | `if t.TYPE_CHECKING:` 导入 `_typeshed`/`typing_extensions`；`try/except ImportError` 可选导入 `cryptography` | AST 识别 `TYPE_CHECKING` 与 `ImportError` 软导入（仅放行非恶意/非跨生态包） | **0 条（PASS）** |
| `psf/requests`（PyPI） | 3 条 `UNLOCKED` | `try/except ImportError` 导入 `simplejson` 后再以 `if has_simplejson:` 二次导入；`TYPE_CHECKING` 导入 `typing_extensions` | 软导入判定 + 同文件可选模块传播 | **0 条（PASS）** |
| `encode/httpx`（PyPI） | 10 条 `AUTO_INSTALL` | `raise ImportError("... `pip install httpx[http2]` ...")` 提示字符串被行级正则误判为自动安装命令 | Python/JS 源码仅在匹配进程执行槽位（`subprocess`/`os.system`/`child_process` 等）时触发 `UNAUTHORIZED_AUTO_INSTALL` | **0 条（PASS）** |
| `pallets/werkzeug`（PyPI） | 9 条 `UNLOCKED` | `TYPE_CHECKING` 与 `try/except ImportError` 及其后续受保护函数内导入 `cryptography` | 同文件可选模块传播 + `TYPE_CHECKING` 识别 | **0 条（PASS）** |
| `urllib3/urllib3`（PyPI） | 2 条 `UNLOCKED` | `try/except ImportError` 兼容 Python 3.14 标准库 `compression` 与 `backports` | 补齐 Python 3.14 `compression` 标准库 + 软导入识别 | **0 条（PASS）** |
| `expressjs/express`（npm） | 1 条 `UNLOCKED` | JSDoc `/* ... require('express') ... */` 注释示例触发 `parse_js_imports` | 保留行号剥离 `/*...*/` 与 `//` 注释 + 识别 `package.json` 自身包名 | **0 条（PASS）** |
| `pallets/click` / `jpadilla/pyjwt` / `axios/axios` / `koajs/koa` | 0 条 | — | 保持 PASS | **0 条（PASS）** |

---

## 四、适用边界、残留限制与「未验证 / 未评」项

- **已验证（本地离线确定性）**：
  - 10 个真实 OSS 生产仓（24 个源码文件 / 23,191 行）+ 6 组 PyPI/JS 边界对照 + 12 例 AI 幻觉负例的 Before/After 离线重放。
  - `--selftest` 扩展至 **22 组**非 `assert`（`python -O` 兼容）回归用例，覆盖正常、边界、校准对照及非法模式/缺失清单/畸形 JSON 报错退出码 `2`（符合 `AGENTS.md:L55`）。
- **明确残留边界**：
  - `try/except ImportError` 放行的是“未锁定软依赖告警（`UNLOCKED_NEW_DEPENDENCY`）”，**绝不放行** `KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR` 或 `CROSS_ECOSYSTEM_CONFUSION`；但如果 AI 故意把一个全新的、未收录的幻觉包名写进 `try/except ImportError` 且同步写进 `pyproject.toml`/`requirements.txt`，清单层仍会将其拦截，而仅出现在 `try/except` 源码块中的全新未知幻觉包属于本离线规则的刻意权衡边界。
  - 若项目直接通过 `importlib.import_module(var)` 动态加载包名，纯静态 AST 无法解析运行期字符串变量。
- **「未验证」与「未评」项**：
  - **未验证**：联网查询 PyPI/npm 注册表实时包龄冷却期、维护者变更历史、下载量突增、Sigstore/npm Provenance 在线验签、GuardDog/Socket 实时行为分析。
  - **未评**：本轮因本地独立评审 CLI（`agy`/`codex`）配额耗尽，未产出独立第三方评分，所有结论均以可复跑离线脚本与真实开源语料实测为准。
