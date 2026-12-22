# 任务收据 Worktree 实时防篡改、引用式 Markdown 锚点门禁与多端模板脱敏导出三仓实测（2026-12-17）

**三行结论**：
1. 为 `scripts/validate_task.py` 增补 `--tree-receipt --worktree <dir>`（核对 `HEAD` 与隔离临时索引 `git write-tree` 实时阻断测后 `TRAP-1` 改码）、解除含 `checkpoints`/`workers`/`max_steps` 规格在 `--tree-receipt` 下的死锁，并新增标准报告 `--verify-evidence <dir>` 证据落盘校验与 `os.fstat` 普通文件／`1 MiB` 上限守卫（`21 -> 25` 项单测 `0` 跳过）。
2. 为 `scripts/check_repo.py` 统一内联与 CommonMark 引用式链接定义（单行 `[id]: target` 及双行 `[id]:\n  target`）的本地路径、越界、`#fragment` 标题锚点与 `#L<start>-L<end>` 行号校验，覆盖本仓 `212` 条及 `Python-Markdown@748c156` `258` 条引用定义 **0 误报**（避免把 MkDocs `mkdocstrings` 的 `[Label][pkg.Class]` 符号交叉引用误判为缺定义，`24 -> 27` 项单测 `0` 跳过）。
3. 补齐 `scripts/export_ai_config.py` 对 `codex/agents/**/*.toml`（含 `tomllib` 语法校验与 BOM 剥离）及 `<tool>/skills/**/agents/openai.yaml` 的白名单支持（`30 -> 33` 项单测），消除 `explore-frontier/SKILL.md` 负触发边界告警并明确 `generic/git-object-delivery.md` 仓内专用边界（`test_template_portability` `7 -> 10` 项）；三座外部开源仓 **8 模块端到端实测**由改前 **`7/32`（`117.629s`）** 提升至改后 **`32/32` 全绿（`123.834s`）**。

## 1. 背景与三项跨模块真实缺陷基线

沿读者实际落地路径（复制 `templates/generic`＋`templates/codex` 到既有仓库 → 用 `docs/07` `run_isolated_slice.sh` 跑隔离切片 → 用 `scripts/validate_task.py` 验收 → 用 `scripts/export-ai-config.sh` 脱敏导出多端配置），实测暴露出三处跨模块断层：

1. **`validate_task.py --tree-receipt` 无工作树实时绑定且锁死多阶段规格**：[06 Hooks](../06-hooks-and-guardrails.md)、[07 工作流](../07-workflows.md) 与 [长任务模板](../../templates/long-task/README.md) 均指引读者运行 `validate_task.py --tree-receipt`，但原脚本既无 `--worktree` 复核工作树实时 `git write-tree`（测后静默改码仍返回 `0`），又在 `object_at` 中拒绝 `checkpoints`/`workers`/`steps_used` 字段，导致 `templates/long-task/task.example.json` 这类带预算或子任务的规格在 `--tree-receipt` 下无论填或不填均无法通过（省略报 `rc=1` `missing_steps_used`，填写报 `rc=2` `unknown fields`）。
2. **`check_repo.py` 漏检 CommonMark 引用式链接定义（`[id]: target`）**：传统 Markdown 项目（如 `Python-Markdown` 的 74 份文档含 `258` 条引用定义，其中 `108` 条指向本地 `.md`）大量使用引用式链接定义；原 `check_repo.py` 标注 `reference links not checked`，使引用定义中的死路径、失效 `#fragment`、越界 `#L` 行号与 `..` 逃逸全部漏检。同时实测发现，MkDocs `mkdocstrings`/`autorefs` 插件使用 `[Label][markdown.extensions.toc.TocExtension]` 语法指向自动生成的 Python API 符号（`Python-Markdown` 含 `19` 处），因此静态门禁必须校验显式 `[id]: target` 定义而非假定所有 `[a][b]` 均存在页内定义。
3. **模板整目录拷贝陷阱与 Codex 角色／`openai.yaml` 导出断链**：`templates/generic/git-object-delivery.md` 属于本知识库根目录运行 `scripts/prepare_git_delivery.py` 的内部说明（引用 `../../docs/collaboration/operations.md`），读者若整目录复制 `templates/generic/` 到外部项目会触发逃逸报错；此外 `scripts/export_ai_config.py` 原白名单未纳入 Codex 子代理角色 `codex/agents/*.toml` 与手动触发策略 `<skill>/agents/openai.yaml`，且 `explore-frontier/SKILL.md` 缺少显式不适用／不触发边界说明。

## 2. 实验设计与三仓样本

全部实测在仓库外临时隔离克隆与 `git worktree add --detach` 副本中离线执行（Python `3.13` `-B`、Node.js `v22.23.2`、Git Bash，零网络请求）：

| 仓库样本 | 固定提交 SHA | 读者任务场景 | 串联的 8 个模块 |
|---|---|---|---|
| `bottlepy/bottle` | `4bf4816ab20852a333c72a535b8b8579b4043522` | 隔离切片收据 `--worktree` 实时防篡改、`task.example.json` 全要素树收据、`--verify-evidence` | `run_isolated_slice.sh` + `validate_task` + `validate_relay` + `check_execution_snapshot` |
| `Python-Markdown/markdown` | `748c156fb811dea9da50731323959c139931e62a` | 258 条引用链接零误报核验、19 文件 `generic`+`codex` 合入、PreToolUse Hook 拦截、多端脱敏导出与切片交付 | `check_repo` + `protect-paths.sh` + `check_harness_and_loading` + `check_rules_file_backdoor` + `export-ai-config.sh` + `check_public` + `prepare_git_delivery` |
| `oil-oil/oil-ui`（二次独立复用） | `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | 保留原生 `skills/` 的存量多语言项目合入模板、导出 `.mjs`+`.toml`+`openai.yaml`、Node+Python 双栈切片防篡改与三仓快照核验 | 上述全部 8 模块联合运行（含 `check_skill_md_gate` 扫描 9 份新旧技能） |

## 3. 前后实测对照（`7/32 -> 32/32`）

| 检查分组 | 覆盖验证项 | 改前（`before`） | 改后（`after`） | 核心实证结论 |
|---|---|---|---|---|
| `P01..P08`（`validate_task` 升级） | `--worktree` 正例、`TRAP-1` 测后改码、`HEAD` 失配、`task.example.json` 树收据、`--verify-evidence`、超限／联接点、`25` 项单测 | `2/8` | **`8/8`** | 测后改 1 行即报 `tree_sha_mismatch`（`rc=1`）；多阶段预算规格死锁解除；Windows 缺失文件保持标准 `ENOENT` ASCII JSON 诊断 |
| `P09..P14`（`check_repo` 引用定义） | 本仓 `212` 条与 `Python-Markdown` `258` 条引用定义、`#L` 行号段、跨行 `[id]:\n  target`、编码中文锚点、围栏隔离、`27` 项单测 | `1/6` | **`6/6`** | 全仓 `1,352+` 文件与 `Python-Markdown` 74 文件 **0 误报**（兼容 MkDocs `mkdocstrings` 交叉引用）；4 类坏引用定义 100% 检出 |
| `P15..P24`（模板合入与多端导出全链） | `explore-frontier` 零告警、19 文件合入 `Python-Markdown`、Codex `.toml`+`openai.yaml` 暂存提升、坏 TOML／越权 YAML／内嵌密钥拦截、全链交付 | `2/10` | **`10/10`** | `export-ai-config.sh` 完整导出 Claude+Codex 角色与 `openai.yaml` 并过 `check_repo`+`check_public`；6 向量红队 **`6/6` 拦截** |
| `R01..R08`（`oil-ui@6abfc51` 二次独立复用） | 存量 `skills/` 共存、9 技能扫描、`.mjs`+`.toml`+`openai.yaml` 导出、Node+Python+引用链接切片、测后篡改阻断、三仓快照、零 AST `assert` | `2/8` | **`8/8`** | 4 套升级单测合计 **`95` 条（`25 + 27 + 10 + 33`）`0` 跳过**；3 份核心脚本 AST `assert == 0` |
| **合计** | **3 座外部开源仓 + 本仓全量（耗时 `117.629s` -> `123.834s`）** | **`7/32`** | **`32/32`** | **主试跑 `24/24` + 二次独立复用 `8/8` 全绿** |

## 4. 证据边界与五分栏说明

- **他仓隔离工作树实做**：在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-oil/oil-ui@6abfc51` 本地隔离副本上完成改前 `7/32` 至改后 `32/32` 对照实测。
- **本仓确定性自测**：8 套仓库核心 `unittest`（`test_validate_task` `25`、`test_check_repo` `27`、`test_template_portability` `10`、`test_config_export` `33`、`test_check_public` `61`、`test_execution_snapshot` `27`、`test_prepare_git_delivery` `16`、`test_validate_relay` `24`）合计 **`223` 项全绿**；`scripts/check_repo.py` 全仓 `0` 错误，`scripts/check_public.py` `1,803` 文件 `0` 命中，`git diff --check` `0` 错误。
- **他仓采用**：`0`（上游开源项目未合入本仓模板或脚本）。
- **未验证**：MkDocs `mkdocstrings` 符号目标在 Python 模块中是否真实存在（需 MkDocs 构建期插件，不在零依赖静态文件检查范围）、闭源客户端在线运行时的技能隐式触发率，以及当前里程碑待跑的在线同模型双仓双臂净收益对照均标为**未验证**。
- **独立盲评**：**未评**（本地独立盲评后端处于配额冷却窗口，未发起重复冷却请求）。
