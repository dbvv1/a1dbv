# 仓内 `#fragment` 锚点校验、Git Worktree 薄中转收据桥接与执行快照源验证三仓实测（2026-12-17）

**三行结论**：
1. 升级 `scripts/check_repo.py` 支持 ATX／Setext／HTML `id`/`name`／`attr_list`／重复标题 `-1` 计数与 `#L<start>-L<end>` 行号区间离线校验（剥离围栏代码块与跨行内联反引号 span），检出并修复本仓 `docs/` 下 **6 处真实失效 `#fragment` 锚点**，全仓 `1,352` 份文档与 `Python-Markdown@748c156`、`bottle@4bf4816`、`oil-ui@6abfc51` 全部 **0 误报通过**。
2. 为 `scripts/validate_relay.py` 增补 `freeze-manifest --git-worktree`、`--git-worktree` `HEAD` 绑定与 `--tree-receipt`（临时索引 `git write-tree` 实时防测后静默改码），并为 `scripts/check_execution_snapshot.py` 增补 `--verify-sources`／`--git-repo` 收据与 Git 对象落盘核验。
3. 三座外部开源仓隔离工作树 **8 模块跨模块契约实测**（含二次独立多语言复用 `oil-ui@6abfc51`）从改前 **`6/32`（主试跑 `4/24`、二次复用 `2/8`，`47.36s`）** 提升至改后 **`32/32` 全绿（`145.661s`）**，3 套单测扩容至 **`75` 条（`24 + 24 + 27`）** 且 4 份核心校验脚本保持 **`0` 条 AST `assert`**。

## 1. 背景与实测问题

2026-12-17 架构复核定位了本仓核心离线校验链的两处真实契约断层：

- **断层 A（`scripts/check_repo.py` 跳过 `#fragment` 掩盖死锚点）**：原实现仅检查本地相对文件路径是否存在（明确标注 `fragments not checked`），导致章节标题重命名后遗留的 6 处跨页 `#fragment` 死链长期漏检，同时若直接按朴素正则扫 `#fragment`，又会在 `Python-Markdown` 等含 Setext 标题、`{#custom-id}` 与跨行反引号代码示例的真实开源仓上产生误报。
- **断层 B（`validate_relay.py` 与 `check_execution_snapshot.py` 无法直连真实 Git Worktree 收据链）**：[07 §7](../07-workflows.md) 的 `run_isolated_slice.sh` 在真实 Git worktree 中产出 `TreeBoundVerificationReceipt`，但 [薄中转校验器](../../templates/long-task/README.md#relay-validation) `validate_relay.py` 既不能直接清单化含 `.git` 目录／worktree 指针文件的真实检出树，也只接受旧式 `report.json` 而拒绝 `TreeBoundVerificationReceipt`；`check_execution_snapshot.py` 则将 `done` 单元的 `receipt_ref` 与 `running` 单元的 `artifact_delta` SHA 视作不透明字符串，未核对落盘收据真伪或 Git 对象存在性。

## 2. 实验设计与固定样本

全部实测在仓库外临时隔离克隆与 `git worktree add --detach` 副本中离线执行（Python `3.13` `-B`、Node.js `v22.23.2`、Git `2.50+`，零网络请求）：

| 仓库样本 | 固定提交 SHA | 语言与文档特征 | 串联模块 |
|---|---|---|---|
| `bottlepy/bottle` | `4bf4816ab20852a333c72a535b8b8579b4043522` | Python 单文件微框架 + `unittest` | `check_repo`（`#L` 行号段）+ `run_isolated_slice.sh` + `validate_relay` + `check_execution_snapshot` + `validate_receipt` + `precheck_sliding_replay` + `score_diff_review_risk` + `validate_task` + `check_public` + `prepare_git_delivery` |
| `Python-Markdown/markdown` | `748c156fb811dea9da50731323959c139931e62a` | 74 份含 Setext、`attr_list` 与跨行反引号的 Markdown 文档 + `unittest` | 原生文档零误报扫描 + `check_worktree_contract.py` 双 worktree 并发写契约 + 完整 8 模块切片交付链 |
| `oil-oil/oil-ui`（二次独立复用） | `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | Node.js ESM（`node --test`）+ Python（`unittest`）+ Skill 参考文档 | 多语言测试门禁 + `#fragment`/`#L13-L18` 联合门禁 + 测后篡改阻断 + 三仓联合执行快照核验 |

## 3. 核心改动与修复清单

1. **`scripts/check_repo.py` + `tests/test_check_repo.py`（`20 -> 24` 项，`0` 跳过）**：
   - 先剥离围栏代码块（`` ``` ``／`~~~`）与不跨空行的 CommonMark 内联反引号代码段（保留原始换行数，确保报错行号 100% 准确）。
   - 解析目标 `.md` 的 YAML frontmatter 之后正文，收集 HTML `id`/`name`、`{#attr}`、ATX `#` 标题与 Setext `===`/`---` 标题，同时登记 GitHub GFM slug（保留双连字符与 `-1`/`-2` 重复后缀）及折叠连字符 `toc` slug；对 `#L<start>(-L?<end>)?` 校验 `1 <= start <= end <= 总行数`。
   - 修复本仓检出的 **6 处真实失效 `#fragment`**：更新 [03 上下文工程](../03-context-engineering.md) 指向 [指令文件决策页](../decisions/instruction-files.md#精简骨架的胜负关键写准选测过滤与环境依赖前置)，并在 [15 任务剧本](../15-task-playbooks.md#5-迁移重构升级与退役)、[16 构建 Agent](../16-building-agents.md#46-可落地的最小-agent-循环参考实现110-行-python-stdlib)、[18 团队落地](../18-team-adoption.md#61-效能可靠性悖论与反虚荣交付遥测)（2 处引用）与 [20 长程编码](../20-codex-long-horizon.md#8-效果校准哪些问题仍值得实测) 补齐历史重命名兼容锚点。
2. **`scripts/validate_relay.py` + `tests/test_validate_relay.py`（`21 -> 24` 项）+ `templates/long-task/README.md`**：
   - 新增 `freeze-manifest [--git-worktree] --root <dir>`；`--git-worktree` 模式下先拦截任意符号链接／Windows NTFS junction（`rc=2`），再跳过 `.git`（目录或 worktree 指针文件）、`__pycache__` 与 `.pyc`/`.pyo`，并核验 `input_root` 实际 `HEAD` 提交等于 `task.input_revision`（失配报 `input_revision_mismatch`，`rc=1`）。
   - `return-check` 新增 `--tree-receipt`：复用 `validate_task.validate_tree_receipt` 校验 `TreeBoundVerificationReceipt`（拦截 `tests_ran == 0` 或 `tests_skipped > 0`），核对 `head_sha == input_revision`，并在 `--git-worktree` 下用隔离临时 `GIT_INDEX_FILE` 实时重算 `output_root` 的 Git Tree SHA——即使测后在允许的 `write_scope` 内改码并同步刷新 `output_manifest`，仍以 `receipt_tree_mismatch`（`rc=1`）精准阻断。既有合成夹具锚 `d8b7dae2...` 保持 100% 兼容。
3. **`scripts/check_execution_snapshot.py` + `tests/test_execution_snapshot.py`（`24 -> 27` 项，`0` 跳过）**：
   - 入口拒绝符号链接／NTFS junction 快照文件（`rc=2`）；新增 `--verify-sources <dir>` 与 `--git-repo <dir>`：逐段拦截 `..` 越界与目录联接点（`rc=2`），离线核验 `done` 单元 `receipt_ref`（兼容 `TreeBoundVerificationReceipt`、`validate_task` 报告与 `validate_relay` 回执，拒绝缺失或 `false-complete`/零测假绿收据，报 `done_receipt_missing_or_unverified`），并经 `git cat-file -e <sha>^{object}` 核验 `running` 单元 `artifact_delta` 的前后 Git 对象真实存在（伪造 40 位十六进制 SHA 报 `running_unverified_git_object`）；全部受检单元核验通过时将 `execution_evidence_status` 置为 `"verified"`。

## 4. 前后实测对照（`6/32 -> 32/32`）

| 检查分组 | 覆盖内容 | 改前（`before`） | 改后（`after`） | 关键实证结果 |
|---|---|---|---|---|
| `P01..P06`（`check_repo` 锚点与行号） | 全仓 `1,351+` 文件、`Python-Markdown` 74 文件、`bottle` `#L` 越界、GBK/ASCII 编码与单测 | `0/6` | **`6/6`** | 全仓 6 处死锚点清零；`Python-Markdown` 74 文件 **0 误报**；`24/24` 单测 `0` 跳过 |
| `P07..P14`（`validate_relay` Git Worktree 桥接） | `bottle` 隔离切片、`write_scope` 越界、测后 `TRAP-1` 改码、零测收据、`Python-Markdown` 双树契约、NTFS junction | `0/8` | **`8/8`** | `run_isolated_slice.sh` 产出的收据直通 `return-check --git-worktree --tree-receipt`；`TRAP-1` 与零测 100% 阻断 |
| `P15..P24`（`check_execution_snapshot` 与 8 模块全链） | `done` 真伪收据、`artifact_delta` 真伪 Git SHA、路径穿越、未改 `docs/21`／`docs/09`／`prepare_git_delivery` 串联 | `4/10` | **`10/10`** | 6 向量红队（死锚点、越界行号、越界写、测后改码、假绿收据、伪造 Git SHA）**`6/6` 拦截**；旧夹具 100% 兼容 |
| `R01..R08`（`oil-ui@6abfc51` 二次独立复用） | Node `node --test` + Python `unittest` + `check_repo` 联合切片、测后篡改、三仓联合快照、`python -O` 零 `assert` | `2/8` | **`8/8`** | 跨三仓 4 单元快照 `execution_evidence_status="verified"`；4 份校验脚本 AST `assert == 0` |
| **合计** | **3 座外部开源仓 + 本仓全量（耗时 `47.36s` -> `145.661s`）** | **`6/32`** | **`32/32`** | **主试跑 `24/24` + 二次独立复用 `8/8` 全绿** |

## 5. 证据边界与五分栏说明

- **他仓隔离工作树实做**：在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-oil/oil-ui@6abfc51` 隔离克隆／worktree 上完成改前 `6/32` 与改后 `32/32` 对照复验。
- **本仓确定性自测**：`test_check_repo`（`24`）、`test_validate_relay`（`24`，Windows 跳过 `1` 条 POSIX `mkfifo`）、`test_execution_snapshot`（`27`）及 `test_validate_task`、`test_config_export`、`test_check_public`、`test_prepare_git_delivery` 全量通过；`scripts/check_repo.py` 全仓 `0` 错误。
- **他仓采用**：`0`（上游开源仓库未合并或采用本仓脚本，仅在本地隔离副本实测）。
- **未验证**：Reference-style Markdown 链接定义（`[text][id]`）、跨仓库远端 URL 锚点可达性、并发写入期间的操作系统级 TOCTOU 竞态拦截均不在本组离线静态脚本能力范围内，标为**未验证**。
- **独立盲评**：**未评**（本轮聚焦确定性离线门禁契约闭环，未将本文档送在线独立评审模型盲评）。
