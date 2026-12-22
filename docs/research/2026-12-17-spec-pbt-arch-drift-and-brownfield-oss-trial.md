# 架构腐蚀门禁、Brownfield 表征门禁与 Spec-Driven PBT 三仓八模块跨链路实测（2026-12-17）

**结论（3 行摘要）**：在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-oil/oil-ui@6abfc51`（Node.js ESM + Python）隔离工作树上，将 `check_arch_drift_and_clones.py`、`check_brownfield_characterization_gate.py`、`check_spec_pbt_gate.py` 与 5 个未修改下游工具（`07` `run_isolated_slice.sh`、`21` `validate_receipt.py` / `precheck_sliding_replay.py`、`09` `score_diff_review_risk.py`、`scripts/validate_task.py --tree-receipt`、`scripts/prepare_git_delivery.py`）串联实测，改前仅 **`2/32`** 通过（主试验 `2/24`、第二次独立复用 `0/8`），暴露 7 类真实跨模块断链与误报/漏检。
**根因与修复**：补齐 `scan-diff` 遗留圈复杂度“只降不升”棘轮、修正 `from . import util` 伪造 8 模块假循环依赖与外部异类名适配器假克隆；补齐 `__init__.py` 门面重导出扇入传播（`markdown/core.py` 扇入 `1 -> 28`、`REVIEW -> HUMAN_GATE`）、跨包同名隔离（消除 `util.py` `19` 处假扇入）、`spec_from_file_location`/`Path` 动态脚本调用识别与 `characterize` CLI；移除 `check_spec_pbt_gate.py` 裸 `assert` 并新增 Python/Node ESM `--probe-spec` 沙箱表达式求值、delta-debugging 最小反例收缩与 `--require-mutant-kill` 非空杀伤校验，同时全量补齐 UTF-8 BOM 与越根软链/NTFS Junction 阻断。
**验收与边界**：改后 **`32/32`** 全绿，三脚本无 `assert` 自测扩至 **`28 + 28 + 29 = 85`** 项（`-B` 与 `-B -O` 双模式全过）；属**他仓隔离工作树实做 + 本仓样板自测**，**他仓采用 = `0`**，独立盲评**未评（`UNREVIEWED`）**，跨语言大型微服务长期演进因果与在线 LLM 自动生成属性测试质量仍标**未验证**。

## 1. 实测对象与八模块串联链路

| 角色 | 模块 / 脚本 | 对应章节 | 本轮是否修改 |
|---|---|---|---|
| 架构适应度门禁 | `experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py` | `docs/09`、`docs/18` | **是**（新增 `scan-diff` 棘轮、修 `from . import` 假环与局部归一化克隆、BOM/Junction 防护，`28/28` 自测） |
| Brownfield 门禁 | `experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py` | `docs/07`、`docs/15` | **是**（门面重导出与动态加载扇入、跨包同名隔离、新增 `characterize` CLI、`0` 用例/越根阻断，`28/28` 自测） |
| 规格不变量门禁 | `experiments/spec-driven-pbt-gate/check_spec_pbt_gate.py` | `docs/09`、`docs/15` | **是**（清零裸 `assert`、新增 Python/Node ESM `--probe-spec` 与 `--require-mutant-kill`，`29/29` 自测） |
| 隔离切片执行器 | `docs/07-workflows.md`（`run_isolated_slice.sh`） | `docs/07` | **否**（原样提取，Git Bash 真实 `git worktree` 执行） |
| 凭证与滑窗校验 | `docs/21-agent-patterns.md`（`validate_receipt.py`、`precheck_sliding_replay.py`） | `docs/21` | **否**（原样提取） |
| 评审风险与任务门禁 | `docs/09` `score_diff_review_risk.py`、`scripts/validate_task.py --tree-receipt`、`scripts/prepare_git_delivery.py` | `docs/09`、`scripts/` | **否**（原样调用） |

三座真实外部开源目标仓（均在隔离副本执行，零污染上游或工作树）：

- **主试验仓 A**：`bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`
- **主试验仓 B**：`Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`
- **第二次独立多语言复用仓 C**：`oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（Node.js ESM `spring.mjs` + Python `build_explorer.py` / `check_update.py`）

## 2. 改前真实失效根因与改后对照（`2/32 -> 32/32`）

| 编号范围 | 真实读者任务场景 | 改前表现（`before`） | 根因定位与修复 | 改后验证（`after`） |
|---|---|---|---|---|
| `P01` | `Python-Markdown` 整包 74 文件循环依赖与克隆扫描 | **FAIL**（误报 8 模块大环 + `HtmlBlockPreprocessor.run` 假克隆） | `from . import util` 误向父包 `markdown/__init__.py` 加边；`_AstNormalizer` 把外部异类名 `HTMLExtractor` 与 `HTMLExtractorExtra` 归一成同一符号。改为子模块精确解析并仅归一化绑定局部变量 | **PASS**（`cyc=0, clones=0`；真 2 节点环 `rc=2` 拦截） |
| `P02–P03` | `docs/09:L827` 承诺的“新增 `CC<=15`，遗留按 diff 只降不升”与跨层策略 | **FAIL**（缺 `scan-diff`，三座真实遗留仓整扫全因历史大函数 `rc=2` 阻断） | 新增基于 `git archive` 快照对比的 `scan-diff --repo --base [--head WORKTREE]`：新增函数卡 `max_complexity`，既有遗留函数卡 `max(base_cc, max_complexity)`，拦截新增跨层导入与新增克隆 | **PASS**（`bottle.py` 新增小函数 `rc=0`；遗留 `_main` 复杂度抬升或 `util->extensions` 逆向导入 `rc=2`） |
| `P04–P08` | UTF-8 BOM 源码/策略、`unittest` `setUpClass` 夹具豁免、越根 Junction 阻断 | **FAIL**（BOM JSON 报错退出 `rc=1`；越根 Junction 静默穿过 `rc=0`） | 全链路 `utf-8-sig` 解码；`os.lstat` 重解析点越根阻断（`SYMLINK_OR_JUNCTION_ESCAPE`）；豁免 `setUpClass` 等标准夹具生命周期钩子 | **PASS**（`5/5` 全过） |
| `P09–P11` | `Python-Markdown` `markdown/core.py` 爆炸半径与跨包同名 `util.py` 隔离 | **FAIL**（`core.py` 扇入仅计 `1` 误判 `REVIEW`；孤立 `tools_extra/util.py` 被误计 `19` 扇入误判 `HUMAN_GATE`；BOM 崩溃） | `_find_fan_in_callers` 解析包 `__init__.py` 门面重导出符号传播外部消费者，并改为包路径感知解析消除末段同名串扰，补齐越根拦截 | **PASS**（`core.py` `fan_in=28 -> HUMAN_GATE`；孤立 `util.py` `fan_in=0 -> AUTO`） |
| `P12–P16` | `parseBoolValue` 与 `bottle.html_escape` 历史怪癖 CLI 表征门禁 + `07/21/09` 切片交付 | **FAIL**（缺 `characterize` CLI，无法核对 `'none'`/`&#039;` 历史怪癖或驱动 `run_isolated_slice.sh`） | 新增 `characterize --legacy <py:fn> --candidate <py:fn> --cases <json>`（支持 `Decimal`/`NaN` 标签与 `0` 用例 fail-closed），串联 `Python-Markdown` 隔离工作树切片与 5 个未修改下游工具 | **PASS**（等价重构 `rc=0`，`&#x27;` 与 `'none'` 静默漂移 `rc=2`；切片至 `prepare_git_delivery` 全绿） |
| `P17–P24` | `python -O` 安全性、`bottle.MultiDict`/`cookie_encode` 与 `Registry` 状态机不变量探针及全链切片 | **FAIL**（裸 `assert` 在 `-O` 下失效；缺 `--probe-spec`，生成器作用域与越根未防护） | 移除裸 `assert`；新增 AST 白名单沙箱（禁 `_` 私有/双下划线属性）`--probe-spec`、delta-debugging 最小反例收缩（`<=3` 步）与 `--require-mutant-kill` 非空杀伤，打通 `bottle` 三门禁 + 五下游工具 | **PASS**（`MultiDict` 变异体收缩至 `3` 步反例；空洞永真规格 `rc=1` 阻断；`bottle` 切片全绿） |
| `R01–R08` | 第二次独立多语言复用（`oil-ui` Node.js ESM `spring.mjs` + Python `build_explorer.py`） | **FAIL**（`0/8`：`spec_from_file_location`/`Path` 扇入计 `0`；ESM 弹簧物理不变量与 `palette` 5 位十六进制怪癖无门禁） | 识别动态脚本加载调用方（`fan_in=2`）；`--probe-spec` 支持 `runtime: "node"` ESM 弹簧往返/零过冲/越界抛错与变异杀伤；串联 `node --test` + `unittest` + 三门禁 + 五下游工具 + 双模式 `85` 项自测 | **PASS**（`8/8` 全绿，三门禁 `-B -O` 自测 `28, 28, 29` 全过） |

## 3. 证据分层与适用边界

- **他仓隔离工作树实做**：`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51` 三仓隔离克隆与 `git worktree` 切片实跑，`before 2/32 -> after 32/32`。
- **本仓样板自测**：三脚本内置回归自测合计 `85/85`（`28 + 28 + 29`）在 `python -B` 与 `python -B -O` 下双模式通过，本仓 `tests/` 下游契约单测全绿。
- **他仓采用**：`0`（尚未被外部开源仓库上游 CI 合入采用）。
- **独立盲评**：**未评（`UNREVIEWED`）**（本地独立评审额度冷却期，未做自评打分替代）。
- **未验证边界**：跨语言大型微服务（Java/Go/Rust/C#）长期演进中的架构腐蚀因果、组织级 CI 阻断人工摩擦，以及在线大模型自动生成 Hypothesis/fast-check 属性测试的误报率与覆盖率仍标**「未验证」**。
