# 14 天 Git 返工率自测脚本跨仓实测记录（`docs/11-community-pulse.md`）

**结论**：在 `pallets/click`（Python CLI）与 `ai/nanoid`（JS/TS 库）两座公开仓的真实 50-commit 历史中，旧版 `measure_14d_rework` 脚本存在 5 类真实失败（无 CLI 入口零输出、Windows 默认代码页下含非 ASCII 提交直接 `AttributeError` 崩溃、将常规多提交迭代误标为紧急返工、空窗口静默输出 `0.0`、非法目录/负数参数未校验），两仓实测均从 **0/5 提升至 5/5**。有效改法已直接写回读者入口 [docs/11-community-pulse.md](../11-community-pulse.md#用本地-git-历史替代主观体感的-14-天返工率自测)。

- **证据口径分层**：外部公开仓实测 = 2 仓（`pallets/click @ 656c391b60`、`ai/nanoid @ ca08cb09b1`，Windows + Python 3.13，未设 `PYTHONUTF8`）；样板自测 = 文档代码块直接提取回归（未新增合成检查器）；他仓采用 = **0**；独立盲评 = **未评（`UNREVIEWED`）**（外部评审后端配额冷却，未补伪分）。

---

## 1. 实测对象与读者入口

- **实际读者入口**：[docs/11-community-pulse.md](../11-community-pulse.md#用本地-git-历史替代主观体感的-14-天返工率自测) 中的 `measure_14d_rework` 脚本。
- **被测真实外部公开仓**（只读临时浅克隆 `--depth 50`，跑完即清理）：
  1. [`pallets/click`](https://github.com/pallets/click)（HEAD `656c391b60`，Python）
  2. [`ai/nanoid`](https://github.com/ai/nanoid)（HEAD `ca08cb09b1`，JavaScript / TypeScript）

---

## 2. 修改前后 5 场景实测对比

| 场景 | 仓库 | 修改前（旧版入口） | 修改后（新版入口） | 用时（旧 → 新） |
|---|---|---|---|---|
| **S1 直接 CLI 跑真实上游历史（`--since-days 365`）** | `pallets/click` | 失败：无 `__main__`，`rc=0` 但 `stdout=0` 字节 | 通过：`rc=0`，`commits_scanned=177`，`touched_files=198`，`multi_touch=163 (0.8232)`，`fix_revert=152 (0.7677)`，列出 Top-5 高频变更文件（`CHANGES.md` 60 次、`src/click/core.py` 49 次等） | `0.074s → 0.195s` |
| **S1 直接 CLI 跑真实上游历史（`--since-days 365`）** | `ai/nanoid` | 失败：无 `__main__`，`rc=0` 但 `stdout=0` 字节 | 通过：`rc=0`，`commits_scanned=50`，`touched_files=52`，`multi_touch=27 (0.5192)`，`fix_revert=0 (0.0)`，列出 Top-5（`package.json` 16 次、`README.*.md` 11–12 次） | `0.066s → 0.168s` |
| **S2 非 ASCII 路径与 UTF-8 `fix:` 提交（`docs/说明_café.md`，默认代码页）** | `pallets/click` / `ai/nanoid` | 失败：两仓均 `rc=1` 崩溃（`AttributeError: 'NoneType' object has no attribute 'splitlines'`，Windows CP936 解码 `git log` UTF-8 失败） | 通过：两仓均 `rc=0`，准确捕获 `fix_or_revert_reworked_within_window=1`（`click`: `6` 提交 `23` 文件 `fix_revert=0.0435`；`nanoid`: `3` 提交 `3` 文件 `fix_revert=0.3333`），且加入 `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` 消除 Windows 终端输出乱码 | `0.168s → 0.178s` / `0.163s → 0.167s` |
| **S3 空时间窗口（`--since-days 1`，0 提交）** | `pallets/click` / `ai/nanoid` | 失败：静默返回 `rework_ratio=0.0`，无 `commits_scanned` 与告警，易被误判为“零返工” | 通过：`rc=0`，`commits_scanned=0`，`multi_touch_ratio=null`，`fix_revert_rework_ratio=null`，输出明确 `warnings` 提示扩大 `--since-days` 或取消浅克隆 | `0.158s → 0.190s` / `0.153s → 0.156s` |
| **S4 非 Git 目录输入** | 两仓临时空目录 | 失败：`rc=1` 抛出未捕获 `subprocess.CalledProcessError`（exit 128） | 通过：明确 `rc=2`，stderr 输出 `Error: fatal: not a git repository...` | `0.157s → 0.156s` / `0.156s → 0.153s` |
| **S5 非法参数（`--since-days -5`）** | 两仓 | 失败：静默返回 `rc=0` 与畸形 `window_days=-5` | 通过：立即校验失败返回 `rc=2`（`Error: since_days and window_days must be positive integers...`） | `0.150s → 0.074s` / `0.154s → 0.073s` |

---

## 3. 关键发现与写回入口的 5 项有效改法

1. **拆分“多提交迭代”与“修复/回滚返工”口径**：`ai/nanoid` 近 50 次提交中 `multi_touch_ratio=0.5192`，主要来自 `package.json` 与多语种 `README.*.md` 常规同步，真实 `fix_revert_rework_ratio=0.0`。旧脚本把所有 14 天内二次触达混称为“紧急修补返工”，会严重误导团队。
2. **修复 Windows 跨编码双坑**：旧脚本 `subprocess.run(..., text=True)` 未指定 `encoding="utf-8"`，在默认 GBK/CP936 环境下遇到含中文/重音字符或 `—` 的提交即崩溃；同时在 CLI 输出阶段若不调用 `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` 并配合 `git -c core.quotepath=false`，非 ASCII 文件路径会在终端出现乱码或八进制转义。
3. **补全零依赖 CLI 入口**：支持 `python measure_14d_rework.py [repo] --since-days 60 --window-days 14 --top 5`，开箱即用。
4. **空窗口显式返回 `null` 与 `warnings`**：避免浅克隆或低频仓把“无样本”误读成 `0.0` 零返工。
5. **失败与非法输入显式 `rc=2`**：覆盖缺失目录、非 Git 目录与非正整数参数（对应 `AGENTS.md` 正常/失败/缺失输入回归要求）。

---

## 4. 适用边界与未验证项

- **提交规范依赖**：`fix_revert_rework_ratio` 依赖提交标题包含 `fix`/`revert`/`hotfix`/`bugfix`/`patch`/`修复`/`回滚` 等词；若团队提交信息高度随意（如仅写 `wip`/`update`），该指标会低估真实返工，需结合 `multi_touch_ratio` 与 `top_churn_files` 人工抽检。
- **浅克隆与 Squash Merge**：CI 默认 `--depth 1` 或长期 squash merge 会压缩提交粒度，使 `commits_scanned` 偏低；脚本仅扫描本地 `git log --no-merges`，不读取远程 Issue/PR 评论。
- **未验证边界**：尚未在超大单体仓（>10 万提交）压测 `git log --name-only` 耗时，也尚无他仓团队长期采用（他仓采用 = 0）；独立盲评因外部评审后端配额冷却标记为 `UNREVIEWED`。
