# 离线多生态 Slopsquatting 与 AI 依赖门禁实验

纯 Python 3 标准库实现，面向 AI 编程场景下的依赖幻觉（Slopsquatting）、跨生态混淆、拼写仿冒与未批准自动安装命令提供零联网、可重跑的离线门禁。

关联核查记录：
- 初版供应链核查：[`docs/research/2026-12-12-slopsquatting-dependency-supply-chain-audit.md`](../../docs/research/2026-12-12-slopsquatting-dependency-supply-chain-audit.md)
- 真实开源仓误报校准实测：[`docs/research/2026-12-12-slopsquatting-gate-real-oss-replay.md`](../../docs/research/2026-12-12-slopsquatting-gate-real-oss-replay.md)
- Monorepo 子包切片、`@types/` 类型解析与 `.svelte`/`.vue`/`.mts` 四仓实测：[`docs/research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md`](../../docs/research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md)

## 检测规则（5 类，默认 `calibrated` 模式）

1. **`UNLOCKED_NEW_DEPENDENCY`**：清单（`package.json`、`requirements.txt`、`pyproject.toml`）或无条件源码 `import` / `require` 引入了本地锁文件（`package-lock.json`、`pnpm-lock.yaml`、`yarn.lock`、`requirements.lock`、`poetry.lock`、`uv.lock`）与 `allowlist.json` 均未收录的第三方包。校准版内置 40+ 条 PyPI `import→发行名` 别名，自动忽略 `if TYPE_CHECKING:` 类型桩、受 `try/except ImportError` 保护的可选软导入（同文件传播）、JS/TS 注释示例与 `package.json` 自身包名。
2. **`CROSS_ECOSYSTEM_CONFUSION`**：在 Python 中引用 npm 流行包（如 `lodash`、`axios`），或在 JS/TS 中引用 PyPI 流行包（如 `requests`、`beautifulsoup4`）（即使写在 `try/except` 中仍阻断）。
3. **`TYPOSQUAT_SIMILARITY`**：长度自适应 Levenshtein 阈值（4 字符不做模糊拼写归类避免短名噪声；5 字符 `dist ≤ 1`；≥6 字符 `dist ≤ 2`）。
4. **`KNOWN_SLOPSQUAT_OR_MALICIOUS_INDICATOR`**：命中已公开披露的 Slopsquatting / PhantomRaven / 仿冒指标（`unused-imports`、`huggingface-cli`、`react-codeshift`、`polymarket-kit`），即使在锁文件或 `try/except` 中仍报 `CRITICAL`。
5. **`UNAUTHORIZED_AUTO_INSTALL`**：在 shell/CI 脚本、`package.json scripts` 或 Python/JS 真实进程执行槽位（`subprocess`/`os.system`/`child_process` 等）中检测未锁定、非离线模式的自动安装命令（`pip install`、`uv pip install`、`npm install`、`pnpm add`、`yarn add`、`npx -y`），避免误报 `ImportError("... pip install ...")` 类错误提示文案。

## 真实开源仓误报校准实测（10 仓 / 24 源码文件 / 23,191 行）

| 指标 | `baseline_r21`（R21 原版） | `calibrated`（校准默认） |
| --- | ---: | ---: |
| 10 个真实 OSS 仓误报率（仓库级 FPR） | 6 / 10（60.0%，32 条误报） | **0 / 10（0.0%，0 条误报）** |
| 6 组 PyPI 别名 / JSDoc / 报错串边界对照 | 0 / 6（0.0%） | **6 / 6（100.0%）** |
| 12 例 AI Slopsquatting 负例检出率（TPR） | 12 / 12（100.0%） | **12 / 12（100.0%）** |

## 快速运行

```bash
# 运行 32 组确定性正例/负例/边界/错误输入自检并输出 results.json（支持 python -O）
python experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py \
  --selftest \
  --json-out experiments/slopsquatting-dep-gate/results.json

# 一键重放 10 个真实开源仓 + 6 组边界对照 + 12 例 AI 幻觉负例（对比 baseline_r21 vs calibrated）
python experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py \
  --replay-oss experiments/slopsquatting-dep-gate/public_oss_corpus/oss_slopsquatting_manifest.json \
  --json-out experiments/slopsquatting-dep-gate/public_oss_corpus/replay_summary.json

# 离线扫描本地项目目录或 Monorepo 子包切片（传 --repo 加载仓根锁文件与工作区包名；越界软链退 2）
python experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py \
  --scan-dir packages/core/src \
  --repo /path/to/monorepo

# 离线扫描 PR 统一 diff（对照仓库锁文件与可选白名单）
python experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py \
  --scan-diff changes.patch \
  --repo /path/to/repo \
  --allowlist allowlist.json
```

退出码：`0` 通过、`1` 命中阻断项、`2` 参数或路径错误。

## 边界说明（未验证项）

本工具为纯离线门禁，**不包含**在线 PyPI / npm 注册表实时信誉查询（包龄冷却期、维护者变更、下载量突增、Sigstore / npm Provenance 在线验签，均标注为 **「未验证」**）；生产流水线应在联网 CI / 私仓代理层叠加在线 SCA。
