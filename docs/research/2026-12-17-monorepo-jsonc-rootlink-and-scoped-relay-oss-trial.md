# Monorepo 根相对链接、JSONC、子包中转切片与层级写冲突跨四仓实测（2026-12-17）

**结论（先给决定）**：在 TypeScript / pnpm Monorepo 与多语种开源仓接入本仓九模块检查与长任务交接链路时，必须：① 按仓库根解析单斜杠 `/...` Markdown 链接并对 `tsconfig*.json`／`jsconfig*.json`／`api-extractor*.json`／`.vscode/*.json` 启用保留行号的 JSONC 剥离，同时在标题锚点保留 Unicode 组合音标（`Mn`/`Mc`/`Me`）；② 在 `validate_relay.py` 用可重复 `--scope <子路径>` 冻结子包切片并叠加整树 Git 越界差量扫描与 `:(glob,exclude)**/<缓存目录>/**` 临时索引过滤；③ 在 `check_execution_snapshot.py` 兼容 `validate_task.py` 校验器回执并拦截父子目录前缀重叠并发写入，在 `check_public.py`／`export_ai_config.py` 区分 `git@<forge>:` SSH 远端与个人邮箱。四座固定提交外部开源仓（`xyflow@a50bf03`、`nanoid@ca08cb0`、`path-to-regexp@fa86f57` 及第二独立复用 `floating-ui@c3042f1`）端到端 32 项验证由改前 **`8/32`**（`36.08s`）提升至改后 **`32/32`**。

## 1. 被测固定外部开源仓与跨模块链路

- **主测对象**：`xyflow/xyflow@a50bf035631cc993177a5d93745363433bba71ab`（`1,121` 个跟踪文件，`@xyflow/react` + `@xyflow/svelte` + `@xyflow/system` pnpm Monorepo）、`ai/nanoid@ca08cb09b1ef3f1a87373f9fc0ebe5d132326e38`（含阿拉伯语 `README.ar.md` 与印尼语 `README.id-ID.md`）、`pillarjs/path-to-regexp@fa86f5718a587553ac87bf293ef553fc41b8c7c5`。
- **第二独立复用仓**：`floating-ui/floating-ui@c3042f1f37d96dfadff1d8894daa31e120d89ed4`（`1,705` 个跟踪文件，含 `11` 份带注释 `tsconfig*.json`／`config/api-extractor.base.json` 与 `.github/workflows/update-snapshots.yml`）。
- **跨模块串联**：[验证决策页](../decisions/verification.md) + [长任务决策页](../decisions/long-tasks.md) + [长任务模板说明](../../templates/long-task/README.md) + [配置导出说明](../../ai-config/README.md) → `scripts/{check_repo,validate_relay,validate_task,check_execution_snapshot,check_public,export_ai_config}.py` + **5 套零改动工具**（[07 隔离切片脚本](../07-workflows.md)、[`check_worktree_contract.py`](../../experiments/worktree-write-contract/README.md)、[`check_harness_and_loading.py`](../../experiments/harness-tax-and-loading-audit/README.md)、`scripts/prepare_git_delivery.py`）。

## 2. 改前失败基线（`8/32`）与四类真实根因

| 模块与检查组 | 改前通过 | 改后通过 | 真实失败根因与修复机制 |
|---|---:|---:|---|
| `check_repo.py` 根相对链接、JSONC 与多语种锚点（`P01..P08`） | `2/8` | `8/8` | ① `xyflow` 子包 README 中 `/tests/playwright`、`/packages/system` 属 GitHub 仓根相对路径，原 `(path.parent / unquoted)` 在 Windows 解析到盘符根误报 `link escapes repository`（修复后对单斜杠路径先校验 `..` 深度不越过仓根再相对 `root` 解析，`/../../outside.md` 仍拒）；② `floating-ui` 11 份 `tsconfig*.json`／`api-extractor.base.json` 含 `//` 注释被严格 JSON 拒载（仅对识别的 JSONC 配置剥离字符串外注释与尾逗号并保留行号，`package.json` 仍保持严格 RFC 8259）；③ Python `\w` 丢弃阿拉伯语 `Mn` 组合音标致 `nanoid/README.ar.md` 误报 4 处断锚（改为保留 Unicode `L*`/`M*`/`N*`，同时仍检出 `README.id-ID.md` 3 处真实未译英文死锚与 `path-to-regexp` `LICENSE.md` 真实缺失文件，并兼容 `#pathToRegexp` 大小写折叠） |
| `validate_relay.py` Monorepo `--scope` 与工作树缓存隔离（`P09..P16`） | `1/8` | `8/8` | ① 新增可重复 `--scope <子路径>`（先逐段拦符号链接／NTFS 联接点，再仅盘点目标子包如 `packages/svelte` + `packages/system` `216` 文件而非整仓 `1,121` 文件），并在 `--git-worktree` 回传时叠加整仓 `git diff --name-only` + `git ls-files --others --exclude-standard` 扫描，确保子包外偷改 `packages/react/*` 仍报 `write_scope_mismatch`；② 修复 Git 非 `:(glob)` 路径规格漏排子目录缓存问题，在 `validate_relay.py` 与 `validate_task.py` 统一改用 `:(glob,exclude)**/{node_modules,.venv,.turbo,.cache,.next,.svelte-kit,__pycache__}/**` |
| `check_execution_snapshot.py` + `check_public.py` + `export_ai_config.py`（`P17..P24`） | `4/8` | `8/8` | ① `check_execution_snapshot.py` 原仅识别 `validate_relay.py` 的 `scope`，漏认 `validate_task.py` 三种输出 `scope`，且并发写冲突仅做字符串精确相等而漏放 `packages/svelte/src` 与 `packages/svelte/src/lib/Flow.svelte` 父子重叠（现按路径段边界拦父子重叠并放行同前缀兄弟目录 `src-utils`）；② `check_public.py` 与 `export_ai_config.py` 将 `xyflow/package.json` 的 `git@github.com:xyflow/xyflow.git` 与工作流 `github-actions@github.com` 误判为个人邮箱（现仅在文件内容扫描放行 Git SSH 远端与 Actions 官方机器邮箱，非 `git@` 的 `<user>@github.com` 个人邮箱与 `--commits` 提交身份仍严格拦截） |
| 第二独立复用（`floating-ui@c3042f1`，`R01..R08`） | `1/8` | `8/8` | `93/93` 文档与 JSON/JSONC 配置零误报通过、`packages/dom` + `packages/core` 子包中转冻结与越界写入阻断、快照父子写冲突拦截及 Git 对象交付闭环一次全绿 |

## 3. 适用边界与证据分层

- **他仓隔离工作树实做**：`xyflow@a50bf03`、`floating-ui@c3042f1`、`nanoid@ca08cb0`、`path-to-regexp@fa86f57` 四座外部真实开源仓隔离工作树 `8/32 → 32/32` 对照实测。
- **本仓确定性自测**：`test_check_repo`（`31`）、`test_validate_relay`（`27`）、`test_execution_snapshot`（`30`）、`test_check_public`（`63`）、`test_config_export`（`35`）等 8 套共 `237` 项单元测试回归。
- **他仓采用**：`0`（全部实验在本地临时工作树执行，未向上游仓库发 PR 或合入）。
- **未验证与独立盲评**：托管 CI 在线运行、跨文件文档构建期宏展开、真实多模型在线双臂推理净收益标为**「未验证」**；本地盲评后端处于配额冷却窗口，独立盲评记为**「未评」**。
