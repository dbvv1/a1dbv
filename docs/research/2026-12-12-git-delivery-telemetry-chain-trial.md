# 跨模块读者任务试跑：`docs/18` → `audit_git_delivery_telemetry.py` 交付遥测实测

**结论**：按 [18 团队落地 §6.1](../18-team-adoption.md#61-效能可靠性悖论与反虚荣交付遥测) 入口对本地 Git 仓库及多提交边界任务执行 `audit_git_delivery_telemetry.py`，修改前 10 项试跑仅通过 **4/10**（暴露出连续返工率突破 `100%` 达 `138.1%`、`git mv` 重命名后返工完全丢零 `0%`、中文路径八进制转义乱码、非法数值参数静默返回 `0` 四类真实缺陷）；修复后常规与 `python -O` 模式均通过 **10/10**，内置自测扩展至 **20/20**。
**适用边界与未验证声明**：本记录仅构成**本仓离线只读实跑与边界回归验证**；**他仓采用记录为 0、独立盲审未评**；浅克隆/单提交初始化仓库不适用于交付趋势判断，组织级因果归因、线上 PR 评审等待时序与工程师真实理解度仍为**「未验证」**。

## 1. 试跑入口与任务设计

- **实际读者入口**：[`docs/18-team-adoption.md` §6.1](../18-team-adoption.md#61-效能可靠性悖论与反虚荣交付遥测) → [`experiments/ai-delivery-churn-audit/README.md`](../../experiments/ai-delivery-churn-audit/README.md) → [`audit_git_delivery_telemetry.py`](../../experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py)。
- **任务 1（本仓真实 Git 历史抽检）**：运行 `--repo . --max-commits 100 --format json`，检验脚本在当前仓库只读历史上的输出、告警及路径完整性。
- **任务 2（多提交交付边界与故障回归）**：覆盖 4 天内连续 4 轮改写同一文件（检验返工率上界 `<= 100%`）、`git mv src/a.py src/b.py` 同提交改写并二次修改（检验重命名连续性）、默认 `core.quotepath=true` 下的中文路径 `docs/中文指南.md`、非法参数 `--window-days 0` / `--max-commits 0` / `--oversized-lines -10`、非 Git 目录、空 Git 仓库与常规/`-O` 自测。

## 2. 修改前 vs 修改后实测对照

| 用例 | 修改前（Before） | 修改后（After / `-O`） | 根因与修复动作 |
|---|---|---|---|
| T1 本仓真实抽检（`--repo . --max-commits 100`） | PASS（`commits=1`, `added=307289`, `churn=0%`, 触发 `OVERSIZED_CHANGE_CONCENTRATION`） | PASS（同左，无路径异常） | 暴露浅克隆/单次初始导入提交边界，写回 `docs/18` 与 `README` 明确前提 |
| T2 多提交连续返工上界 | **FAIL**（`churn_14d_pct=138.1%`, `580/420` 行） | **PASS**（`76.19%`, `320/420` 行） | 原 `min(add_n + del_n, recent_added)` 双计修改行且未消耗历史新增行；改为按文件 FIFO 消耗未返工新增行并仅计 `del_n > 0`，保证 `0% <= churn <= 100%` 且纯追加计 `0%` |
| T3 `git mv` 重命名连续性 | **FAIL**（`churn_14d_pct=0.0%`, `hot_churn_files=[]`） | **PASS**（`37.5%`, `src/b.py: 60` 行，无 `=>`） | 新增 `_parse_numstat_rename` 解析 `a => b` 与 `dir/{a => b}`，迁移 `file_history` 与 `file_churn_lines` |
| T4 中文 UTF-8 路径 | **FAIL**（路径被八进制转义为 `"docs/\344\270\255..."`） | **PASS**（`docs/中文指南.md: 30` 行） | `git log` 增加 `-c core.quotepath=false` |
| T5–T7 非法参数（`--window-days 0` / `--max-commits 0` / `--oversized-lines -10`） | **FAIL**（均静默返回 `rc=0`，`--max-commits 0` 误报 `PASS`） | **PASS**（均 `rc=2` 且无 Python 堆栈） | `analyze_repo` 入口增加正整数与 `[0, 100]` 阈值校验并捕获 `parse_git_log` 异常 |
| T8 非 Git 目录 / T9 空仓库 | PASS（`rc=2` / `rc=0`, `commits=0`） | PASS（同左） | 回归保持 |
| T10 `--selftest`（常规 + `-O`） | PASS（`14/14 PASSED`） | PASS（`20/20 PASSED` ×2） | 新增 T15–T20 覆盖有界返工、重命名、UTF-8、纯追加零误报、非法参数与 CLI 退出码 `2` |
| **合计与耗时** | **4/10 PASS**（`37.91s`，含 14 项双模式自测） | **10/10 PASS**（常规 `27.88s` / `-O` `28.30s`） | 零新增合成检查器；所有改法已写回 `docs/18` 与实验 `README` |

## 3. 适用边界与诚实分层

1. **适用前提**：目标仓库需为非浅克隆且包含至少 `14` 天跨度的多条常规提交；单次初始化导入提交（如本仓 T1 仅 1 条导入提交 `307,289` 行）必然触发 `OVERSIZED_CHANGE_CONCENTRATION` 且返工率为 `0%`，不能据此判断团队健康度。
2. **纯追加 vs 返工语义**：修复后仅将窗口内删除/改写行（`del_n > 0`）计为返工，纯向文件尾部追加新函数（`del_n == 0`）不再触发误报返工。
3. **证据分层**：
   - **已在本仓完成**：离线脚本缺陷修复、20 项常规与 `-O` 自测、10 项修改前后实跑对照、全仓门禁复核。
   - **未验证**：真实多团队长期 PR 平台等待时序、组织级因果归因与工程师理解度测评；**他仓采用 = 0**；**独立盲审 = 未评**。
