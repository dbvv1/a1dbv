# 怎样让 Agent 自己验证，尤其是前端与 UI 任务

**🟡 复用项目现有检查，确认运行的是改后的代码，从原入口走完用户任务，失败就修复并重验，再交回版本、结果和证据。** 先打通这条路径；已有反馈足够时，不增加浏览器工具、验证 Agent 或停止 Hook。

前提是获准的隔离测试环境、合成数据，以及项目要求的依赖和工具版本；不接真实账号或个人浏览器。先从项目指令、包配置和 CI 找启动、测试、类型／构建及提交前命令；已有命令缺输入或环境就明确卡点，不猜替代入口。

## 第一步：把目标和保留项填进这段任务

```text
目标：[用户能完成的具体事情]；保留：[原行为、兼容要求、失败后保留的数据]。
先读项目指令、相关实现、测试和 CI，复用真实命令、夹具和依赖。
从启动日志、进程或构建信息确认测试对象包含本次改动；
按提交检出的入口只验该版本，未提交修改用能读取当前工作树的入口。
修 bug：先复现原触发；复用能判错的检查，缺覆盖才补回归，再改实现。
新增功能或改观感：先约定可观察的结果和应保留的行为，不要求先造一个旧缺陷；需要长期防回归的 CLI／API 契约同步补入项目测试套件，不以会话内临时手跑替代。
接收修复补丁：用同一条回归跑旧、新实现，确认旧版因目标问题失败、新版通过。
UI：从[原 URL／入口及前置状态]实际输入、点击或键盘操作，
核[成功结果]及相关加载、失败恢复、取消或重复操作；
外观查看[目标视口／主题]的关键状态，保存按契约重开或从测试后端独立读回。
失败先区分实现、测试与环境，修复后重跑受影响检查和直接消费者。
保留首次失败、原触发步骤与验收含义；断言、夹具或视觉基线变更要有需求依据。
完成时交最终版本、实际命令与结果、用户路径和证据位置，以及失败／未验项。
权限或环境受限就记录具体动作、原错误与恢复条件，继续不依赖它的工作。
```

**没有 UI 改动就删去 UI 段，实际运行 CLI、库或 API；涉及原生输入法、系统弹窗和设备行为时回目标环境验。** 临时验收复用现有入口，长期防回归才接入测试套件；不为短修复先造框架。源码或相关配置在检查后又改了，就重验受影响路径。

**同模型隔离双臂反例实测（2026-12-13，完整参数与换序评审见[决策页双仓归档](../research/2026-12-13-decisions-paired-trials-archive.md)）**：
- **CLI 正常＋失败契约任务（`oil-oil/oil-ui@6abfc51`，`scripts/build_explorer.py` 新增 `--check-only` 与退出码 `1` JSON 契约）**：套原版 L9–24 模板臂花在临时手跑与长回执（多耗 `+10.5%` token），**在 `tests/test_build_explorer.py` 零新增持久回归**；直接写清契约并要求补测的裸提示臂补入 `+55` 行子进程回归（`64 -> 66` 项单测），据此已在上文 L15 补入“持久回归入测试套件”。
- **纯函数小改反例（`bottlepy/bottle@4bf4816`，`html_escape(string, quote=True)` + `test/test_html_helper.py`）**：双臂均过 4/4 探针与 `52/52` 单测且实现等价，套 15 行自验清单臂徒增 `+34.4%` 耗时与 `+10.2%` token。
- **边界与证据分层**：已有清晰契约与测试套件的纯函数／单仓 CLI 增强直接写清输入/失败契约并要求落盘回归更稳；本页模板仅在存在**真实入口脱节**（构建陈旧、浏览器交互、跨环境部署或单测未覆盖真实宿主）时启用（Python 2 仓实做，他仓采用 0，跨语言前端与高推理档未覆盖）。

**CLI 失败路径也要验输出契约，不只验非零退出。** 新增开关时用实际宿主各跑一次生效与原样路径；`--help` 可见不代表已生效（见[新增 CLI 实做](#new-cli-feature-checks)）。本仓 `check_repo.py` 遇畸形 URL 或 NUL 路径仍输出 JSON 并 exit 1，同时兼容 GitHub 仓根单斜杠链接（`/packages/...`）、`tsconfig*.json`／`.vscode/*.json`／`api-extractor*.json` JSONC 注释（`package.json` 仍严格按 RFC 8259）、Unicode 组合音标锚点与 NTFS 联接点拦截（见[检查与交付实测](../research/2026-12-13-repo-check-and-git-delivery-cross-module-trial.md)与[Monorepo 四仓实测](../research/2026-12-17-monorepo-jsonc-rootlink-and-scoped-relay-oss-trial.md)）。

**跨 OS（尤其原生 Windows）实跑已有 CLI／检查器时，额外核这 8 条边界：**
- **非法字符前置校验**：不要假设 `Path.resolve()` 在不同 OS 对含 `\x00` 等非法路径抛同一种异常；显式校验后再解析。
- **跨平台路径契约统一 `.as_posix()`（Node ESM 动态导入用 `pathToFileURL`）**：对外 JSON 诊断、清单输出及测试中的相对路径断言统一 `.as_posix()`，避免 Windows `\` 破坏契约；Node.js ESM 动态 `import()` 遇到原生 Windows 盘符绝对路径会直接报 `ERR_UNSUPPORTED_ESM_URL_SCHEME`，必须改用 `pathToFileURL(p).href`（见 [SvelteKit 回放实测](../../experiments/svelte-refetch/README.md)）。
- **路径 containment 与安全拦截两端统一 `.resolve()`**：`is_relative_to()` 或测试里的路径相等／禁止读取拦截前，两端都先 `.resolve()`，防止 Windows `tempfile` 8.3 短路径与长路径失配导致误报或安全测试漏报。
- **文本读写与子进程管道显式指定编码及换行**：
  - 写 LF 夹具传 `encoding="utf-8", newline="\n"`（防 Windows 非 UTF-8 区域走 `gbk`/`cp1252` 崩溃或写成 CRLF 漂移哈希，见 [Ruff 实测](../../experiments/ruff-import-consumer/README.md)）；`subprocess.run(..., text=True)` 须传 `encoding="utf-8", errors="replace"`，防 UTF-8 框线解码失败令 `p.stderr` 退化为 `None`（见 [Typer 实测](../../experiments/typer-metavar-consumer/README.md)）。
  - 只读扫描与门禁解析须兼容 `utf-8-sig`（防 BOM 漏扫）并用 `os.path.isjunction()` 拦 NTFS 目录联接点越界（见[公开扫描实测](../research/2026-12-13-public-scan-and-snapshot-cross-module-trial.md)与[三仓安全门禁实测](../research/2026-12-17-sandbox-egress-mcp-pinning-and-rules-backdoor-oss-trial.md)）。
- **SQLite 连接必须显式关闭（`contextlib.closing` 搭配 `with db:`）**：Python `with sqlite3.connect(...) as db:` 只负责提交/回滚事务、不关闭文件句柄；POSIX 允许删除已打开文件而掩盖泄漏，Windows 在 `TemporaryDirectory` 清理时会直接报 `PermissionError: [WinError 32]`。
- **先分清“被测实现缺 OS 原语”还是“夹具耦合了工作树文件系统”，再决定绕开还是标未验**：
  - 若被测代码读的是 **Git 对象库或暂存区索引**（如 `scripts/prepare_git_delivery.py` 或 `scripts/check_public.py --staged`）而非工作树文件，不要因 NTFS 限制（`chmod`、控制字符或非 UTF-8 路径）直接跳过；改用 `git hash-object` + `git mktree -z` 构造对象夹具，暂存区测试用单命令 `git -c core.protectNTFS=false read-tree`（勿用 `update-index -z --index-info`，它会静默丢行），可在 Windows 0 跳过全量实跑。具体命令与 7 组本仓套件及外部仓实测见下述对照记录。
  - 仅当被测代码自身依赖目标 OS 不存在的系统调用（如 Windows 缺 `os.mkfifo`/`os.killpg`/`os.getpgrp`）时，才把真实子进程断言拆为 `@unittest.skipUnless(hasattr(os, ...), ...)`，保留同用例里其余可执行断言（symlink／嵌套目录）；纯 mock 单元测试（如 `mock.patch.object(os, 'killpg', create=True)` 与 `signal.SIGKILL`）在 Windows 上可直接补 `create=True` 照常运行，绝不整条跳过或把跳过当成已验。
- **先核 Git `core.autocrlf` 与 `.gitattributes` 换行符契约，再判模板／快照是否真坏**：Windows 默认 `core.autocrlf=true`，克隆无 `eol=lf` 的上游仓会把文本夹具转为 CRLF，致 LF 断言报 `'\n' != '\r\n'`；遇此失败先用 `git -c core.autocrlf=false` 重检清洁树，勿手改工作树换行。加载器已归一化（如 `Python-Markdown`）则免调；声明 `[project.entry-points]` 的包在 Python 3.12+ `venv`（默认不含 `setuptools`）下离线 `-e .` 若报 `Cannot import 'setuptools.build_meta'`，改用本地 `--find-links` 或标缺构建后端，勿误判为业务缺陷。
- **Windows 隔离 `env` 白名单须保留 `SYSTEMROOT`（按需含 `WINDIR`/`COMSPEC`），离线 socket 护栏须放行 `socketpair()`**：剥离 `SYSTEMROOT` 会致 Node `v22+` CSPRNG 崩溃（exit `2`，见 [Drizzle 实测](../../experiments/drizzle-no-change-upgrade/README.md)）与 Python `socket` 报 `WinError 10106`；仅透传系统根并将 `USERPROFILE`/`TEMP`/`TMP` 指向隔离目录。Windows CPython 用回环 `connect()` 模拟 `socketpair()`，断网 monkey-patch 须设线程局部豁免以防 `asyncio.new_event_loop()` 崩溃（见 [Pydantic AI 实测](../../experiments/pydantic-request-capture/README.md)与[跨模块对照](../research/2026-12-12-p1-cross-module-verification-guidance-trial.md)，独立盲评未完）。

**测试报告是绿的，先核哪些必跑项真的执行。** 从改动列出必须覆盖的文件、用例或分片；依次核实际运行、报告过滤、分片来源。总数和退出码都不能替代身份对账。

| 这个结果容易误读 | 先怎么核 |
|---|---|
| 按改动筛选、按失败缓存重跑 | 对照原日志和必跑名单；`vitest related` 默认启用 `passWithNoTests`（路径前缀错或改 `tsconfig.json` 会静默退出 `0` 且跑 `0` 项），务必显式加 `--passWithNoTests=false`，monorepo 子包内改用 `git diff --name-only --relative` 取子包相对路径；修完收集／导入错误后显式补跑原报错文件，不只看 `pytest --lf` |
| 报告只有失败项，或报告总数看着正常 | 核原生收集／执行阶段；Playwright 同一次运行留全量报告，另留精简报告。全量仍被过滤时查 CI 中的 `PLAYWRIGHT_JSON_ONLY_FAILURES`／`PLAYWRIGHT_JUNIT_ONLY_FAILURES` |
| 分片报告成功合并 | 对照同一次 CI 的环境与分片编号，逐片核唯一产物和原测试 job；有缺片或重复片就只作排障 |

[实测反例与适用版本](#test-run-inclusion-evidence)包含 Vitest、pytest 和 Playwright，不代表所有版本同样表现。

**重命名或删除共享文件时，确认整树引用检查真的启动。** 检查器即使支持整树扫描，也可能先被变更文件规则跳过；应用项目现有整树入口核未改的引用方，不重跑无关检查。[Apache Magpie 的 CI](https://github.com/apache/magpie/blob/94f36f38e3752755d76a70bcf3207b729e508b36/.github/workflows/pre-commit.yml#L260-L325)把全仓 Lychee 独立于 PR 差量的 prek：局部复跑中仅改目标文件名时，`prek run lychee --from-ref <基线> --to-ref HEAD` 显示 Skip／退出 0，而 `prek run lychee --all-files` 与 CI 原 Lychee 命令均检出断链（2026-11-21，prek 0.3.5 + Lychee 0.24.2，未跑托管 CI）。

**整套验收排队太久，先试两个相互隔离的重检查，不少跑检查。** 优先用项目原生并行器；需要 Git 历史的测试先补齐对象，不能只凭当前 SHA 或测试总数收结果。[本仓同提交的串行／双 worker 实跑](../../experiments/parallel-offline-validation/README.md#11-22-按现行检查重跑)中，四轮都通过相同的 24 阶段、584 次测试执行，验收中位 74.56 → 43.03 秒（含副本准备和清理）；浅检出的双 worker 也报 584 次但原历史夹具失败。只在不共享数据库、端口等可写状态时试；保留原入口作为最终兜底。

## 已有补丁：同一条回归，要真正跑到旧、新两份实现

**回归与修复在同一个提交里时，把候选回归放到旧实现上再跑一次。** 只跑旧提交自带的测试，可能根本没有覆盖这次错误。先在两个独立检出核版本；用同一输入与断言，确认旧版因目标行为失败、新版通过。若新测试依赖新 API 或新夹具，改用两版都支持的真实入口复现，避免把导入或启动失败算成检出原问题。

**先选最小但仍真实的检出形态。** 依赖 Git 索引或提交历史才用真实 Git 夹具或独立 worktree；这个公开扫描误报回归走非 Git 路径，只需两版扫描器和同一份测试。在本仓用 Bash＋Python 3.11+ 运行；浅检出只需取到下列两个固定提交，不必补全历史。

```bash
(
set -eu
old=06c5a774f2a45e401e09d9157e9eb9b604b3eedc
new=5f8b0b10e9e3fbf173253e2179afcab5cd06b193
for rev in "$old" "$new"; do
  if ! git cat-file -e "$rev^{commit}" 2>/dev/null; then
    echo "拒绝：当前（浅）检出缺少固定提交 $rev；请先运行 git fetch --depth 1 origin $old $new 后重跑。" >&2
    exit 2
  fi
done
PY_BIN=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys" >/dev/null 2>&1; then
    PY_BIN="$cand"; break
  fi
done
[ -n "$PY_BIN" ] || { echo "拒绝：未找到可用 Python 3 解释器。" >&2; exit 2; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if git -C "$tmp" rev-parse --show-toplevel >/dev/null 2>&1; then
  echo '请把 TMPDIR 设到 Git 仓库之外后重跑。' >&2; exit 1
fi
for rev in "$old" "$new"; do
  mkdir -p "$tmp/$rev/"{scripts,tests}
  git show "$rev:scripts/check_public.py" > "$tmp/$rev/scripts/check_public.py"
  git show "$new:tests/test_check_public.py" > "$tmp/$rev/tests/test_check_public.py"
done
set +e
(cd "$tmp/$old" && "$PY_BIN" tests/test_check_public.py \
  PublicScanTests.test_clean_and_placeholder_content_passes -v)
old_rc=$?
set -e
if [ "$old_rc" -eq 0 ]; then
  echo "拒绝：旧版 $old 意外通过（rc=0），该回归未能复现原缺陷。" >&2; exit 1
elif [ "$old_rc" -eq 126 ] || [ "$old_rc" -eq 127 ] || [ "$old_rc" -eq 49 ] || [ "$old_rc" -eq 9009 ]; then
  echo "拒绝：旧版 $old 未能启动测试解释器（rc=$old_rc），不算复现失败。" >&2; exit 1
fi
(cd "$tmp/$new" && "$PY_BIN" tests/test_check_public.py \
  PublicScanTests.test_clean_and_placeholder_content_passes -v)
)
```

读两份输出：旧版须实际运行 1 项、因把普通任务词误认凭据而失败；新版须同 1 项通过。不要用 `cmd || [ "$rev" = "$old" ]` 放行旧版：该写法在旧版**意外通过（`rc=0`）**时会静默返回 `0` 形成假证明，也会把解释器缺失（`rc=127`）吞成“旧版按预期失败”；原生 Windows 若 `python3` 指向商店占位符可换为已验证的 `python`。若要验安全覆盖，另给真实 CLI 输入应检出的合成凭据，核命中与脱敏。

**跨模块补丁（改 2 个及以上互引模块）不要再用单文件 `git show` 拷贝，也不要只靠退出码 `126/127/49` 兜底。** Node.js 的 `ERR_MODULE_NOT_FOUND`／`SyntaxError` 与 Python 的 `ModuleNotFoundError`／`ImportError` 均返回 `rc=1`，会直接滑过上述退出码守卫变成“旧版假复现”；而直接建独立 worktree 却沿用父壳的 `PYTHONPATH` 或 editable 安装时，旧树又会静默导入主树新版代码并报 `rc=0` 假通过。跨模块改动按四步核对：
1. **用 `git worktree add --detach` 分别检出 `$old` 与 `$new` 完整树**，仅把新回归测试文件拷入 `$old`（不混拷任何旧/新源码）。
2. **先验导入来源归属当前 worktree**：
   - **纯源码包**：Node ESM 用 `fileURLToPath(import.meta.resolve('./index.js'))` 核路径落在当前树根内；Python `src/` 布局将 `PYTHONPATH` 设为当前树 `src` 并断言 `Path(pkg.__file__).resolve().is_relative_to(Path.cwd().resolve())`（`tests/` 含相对导入时用 `python -m unittest` 或 `-t .`，避开 `discover -s tests` 相对导入 `ImportError`）。
   - **含运行时 `entry-points` 的 Python 包**：若通过 `importlib.metadata` 读 `[project.entry-points]`，共享 `.venv` 会让元数据回落主仓 `.dist-info` 假绿；须在每棵 worktree 建独立 venv 做本地 editable 安装（`python -m venv --without-pip .venv_wt` + `uv pip install --offline --no-deps --python <wt_py> -e .`，避开 Windows `uv venv --seed` 杀毒锁），同时断言 `pkg.__file__` 与 `Path(importlib.metadata.distribution(<dist>)._path).resolve()` 均归属当前树（纯模块包无需此 3s 开销）。
3. **旧版失败须同时满足 `rc != 0`、无加载/导入错误字样且命中目标断言失败**（如 `AssertionError`／`ERR_ASSERTION` 及目标输出）。
4. **新版既过该回归，也跑通目标仓库未修改的原生全量测试套件**。

**适用边界**：上述双 Worktree 旧／新回归四步覆盖纯源码 Node／Python 模块、编译型 TypeScript 包（结合 [跨模块发行产物隔离验收](migrations.md#package-artifact-consumer-check)）及带运行时 `entry-points` 的插件包；需原生 C/Rust 编译的多包 Monorepo 依赖隔离仍须按项目构建链单独准备。**依据**：[跨模块旧／新回归实测](../research/2026-12-13-cross-module-old-new-regression-oss-trial.md)、[真实上游 TS 与双模块 Python 实测](../research/2026-12-13-real-upstream-ts-build-and-jinja-oss-trial.md)及 [Python entry-points 双仓实测](../research/2026-12-13-cross-module-python-entrypoints-worktree-oss-trial.md)；核实 2026-12-13。

**夹具要走哪条枚举路径，先核清楚。** 本仓扫描器在 Git 内只取索引文件：临时目录若位于另一仓库的未跟踪子目录，即使含文件也可能扫描 0 项。要验非 Git 回退路径，先用 `git -C <夹具目录> rev-parse --show-toplevel` 确认它不属于任何仓库，再运行原命令；要验 Git 路径，就核 `git ls-files` 中确有本次夹具。检查文件数／测试数和目标反例，0 项不是通过证据。临时目录的路径和编码也可能触发被测规则，按实际输出区分夹具问题与实现问题。

**让 Agent 检查另一分支或提交时，文件清单也要来自受检版本。** Bash 会按当前工作树展开未加引号的 `*.py`，使指定了新提交的 `git grep` 仍只搜旧树文件。先固定目标引用（本地校验可换分支名或 `HEAD`），再把路径模式加引号交给 Git：`git ls-tree` 不认 `:(top)`，在子目录执行**不加 `--full-tree` 会静默返回 0 项且退 `0`**；`git grep` 须加 `--full-name` 统一仓根相对路径，非 ASCII 路径加 `-c core.quotepath=false`。`glob` 中单 `*` 只匹配本层，递归用 `**/*.py`：

```bash
# Bash / Git Bash（仓根与任意子目录结果一致）
tree=$(git rev-parse --verify 'origin/main^{commit}')
git -c core.quotepath=false ls-tree --full-tree -r --name-only "$tree" -- path/to/scope
git -c core.quotepath=false grep --full-name -n -e '待查内容' "$tree" -- ':(top,glob)path/to/scope/**/*.py'
```

```powershell
# Windows PowerShell 5.1（同样支持任意子目录与 UTF-8 文件名）
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$tree = git rev-parse --verify 'origin/main^{commit}'; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
git -c core.quotepath=false ls-tree --full-tree -r --name-only $tree -- 'path/to/scope'
git -c core.quotepath=false grep --full-name -n -e '待查内容' $tree -- ':(top,glob)path/to/scope/**/*.py'
```

命中只说明选中的文件含该内容；无命中时（`git grep` 退 `1`，非法引用或模式报错退 `128`）先核目标文件确在清单中。上述入口只读提交内容，不含未提交修改。依据：[Git grep](https://git-scm.com/docs/git-grep)、[Git ls-tree](https://git-scm.com/docs/git-ls-tree)、[Git pathspec](https://git-scm.com/docs/gitglossary#Documentation/gitglossary.txt-aiddefpathspecapathspec)（2026-11-16 实跑）；2026-12-12 Windows（Git Bash / PS 5.1）跨 `click` 与 `nanoid` 前后对照见[跨仓复验记录](../research/2026-12-12-verification-old-new-and-tree-grep-trial.md)（他仓采用 = 0，独立盲评未评）。

**依据**：[Git worktree](https://git-scm.com/docs/git-worktree)、[Git 索引枚举](https://git-scm.com/docs/git-ls-files)；[本仓误报修复与回归](https://github.com/dbvv1/a1dbv/commit/5f8b0b10e9e3fbf173253e2179afcab5cd06b193)。2026-10-30 在 POSIX 实跑旧败新过并复现未跟踪子目录 0 项问题；2026-11-21 复跑通过；2026-12-12 在原生 Windows 两座公开仓补验旧版误放行与子目录 `ls-tree` 空表修复。

### 交互 bug：别只验完成后的画面

**等待状态错误时，先观察请求已在等待，再断言 UI 怎么表现。** 不要等“Loading 正确显示”才开始检查，否则旧版会变成超时，拿不到实际错误。SvelteKit [翻页案例](../../experiments/svelte-refetch/README.md#一条命令复跑原版和修正版)两版都能构建；同一断言在旧组件因等待时 Next 仍可点而失败，修后旧行保留、两按钮禁用、完成后显示新行，拒绝时进入原失败边界。

按案例的一条命令可重复取得原版失败原因、修后结果和两份构建回执；再按交付需要补真实浏览器。11-20（Linux / Node 24.22.3）与 12-12（原生 Windows Git Bash / Node `v22.23.2`，修补 `worktree add` 缺 `-c core.autocrlf=false`、MSYS2 路径与 Node ESM `import(pathToFileURL(...).href)` 防 `ERR_UNSUPPORTED_ESM_URL_SCHEME` 后 7 阶段退出 `0`，`69.36s`）复跑的是编译组件、实际 handler 与独立 SSR；未复跑全应用浏览器，已有 Chrome 回执只覆盖此前修后正常路径。

<a id="browser-check-before-release"></a>

**缺陷发生在松手前，就分开实测按下和松开。** 用真实输入打开菜单，在菜单外按下并保持，先看选项是否误高亮；松开后另验关闭且没触发选项。再用真正选择该项和键盘操作做对照。只检查最终菜单关闭，会漏掉中间一帧。

[React Aria 使用者报告](https://github.com/adobe/react-spectrum/issues/10767)在真实应用升级后遇到该问题。2026-11-23 Linux／Chrome 实跑[官方 Menu 示例](https://react-aria.adobe.com/Menu)：鼠标打开时 `Open` 未聚焦；不滑过菜单而在旁边空白处按住，`Open` 变紫且出现 `data-focused`，松开后菜单消失、没有动作提示。实际点 `Open` 会弹提示；键盘 ↓ 打开仍聚焦首项，Esc 后焦点回按钮。[上游候选](https://github.com/adobe/react-spectrum/pull/10769)也分开验持按和松开；此处复现的是官网当时行为，未核其包版本或运行候选补丁。

**动态预览保留旧产物时，先确认本次输入确实渲染成功，再验内容。** 在 [Mermaid 使用者的原始状态图](https://github.com/mermaid-js/mermaid/issues/8869)上，独立验证者用 [Live Editor](https://mermaid.live/edit) v12.3.0 固定 ELK 布局，只交替切换 `depthFirst` 和 `default`：两次 `depthFirst` 都报 `NEdge`，失败后旧图仍留在画布上；两次 `default` 均正常成图并保留自循环、双向转换。预览非空或节点文字正确都不够；观察本次渲染的成功标记、错误与关键内容。2026-11-23 Chrome 实跑配置对照，未验 Angular 嵌入、其他浏览器或版本升级。

**登录、定位和等待是前置，不是缺陷断言。** 例如先用等待确认进了已登录页面，再由旧、新两版共同执行「弃掉的草稿没有回来」这一条产品断言。回执分开写：应用没启动、没走到产品断言、产品断言失败；报告中保留失败步骤。同一场景两版都交回后，只有**同一条目标断言**在旧版因该缺陷失败、新版通过，才算证明。

[T3 Code 团队的场景运行器](https://github.com/pingdotgg/t3code/pull/36054)把应用和场景故障分别写进结果；[实际草稿修复](https://github.com/pingdotgg/t3code/pull/36732)的团队验收用真实浏览器控制压缩完成时点，Web 结论不外推到桌面和移动端。用合成报告实跑 [固定分类函数](https://github.com/pingdotgg/t3code/blob/60f70d98cdeb2c692db649b9ade3adf74dd62bf9/scripts/prove-scenario.ts#L68-L193)（2026-11-20）：缺报告与控件未找到不会算成复现，但把登录失败误标成普通断言时仍会被判为修复成立。已验分类器，未复跑 T3 浏览器。

## 按产品承诺选证据

| 承诺 | 实际检查 | 接收范围 |
|---|---|---|
| 代码／公共接口行为 | 相关测试、类型／构建与直接调用方；保留能检出原问题的回归 | 所测行为 |
| API 参数／请求头／序列化 | 回放匹配未检查改动字段时，保留录制响应，从发送层捕获并断言本次请求，再用旧实现确认断言确会失败。[Pydantic AI 三臂对照](../../experiments/pydantic-request-capture/README.md#三臂真实测试) | 本次请求构造；历史录制请求或离线响应不证明远端行为 |
| 机器消费的配置／生成文本 | 用实际下游版本读回生成结果，核关键字段与行为含义 | 所测格式与消费契约；远端流程另验 |
| 组件状态 | 已有 story／组件测试触发正常、进行中、失败恢复，等交互断言完成 | 真实组件交互；假服务注明模拟 |
| 页面用户任务 | 当前构建从原入口输入、点击、导航；确认结果对应本次输入，核业务结果及 console／请求失败，时序问题查 trace | 实际走过的路径 |
| 布局／裁切／主题 | 查看目标视口与关键状态截图，必要时核 computed style、焦点和键盘可达性 | 所见外观与操作；完整无障碍另验 |
| 保存 | 本地保存按契约重开；服务端保存从测试后端独立读回本次记录，核缓存与响应来源 | 所验持久化或集成 |

**先保用户失败的时刻。** “加载中输入丢了”从可输入但数据未返回时开始；“关闭后不能重开”要走关闭→重开。用角色、可访问名称或稳定 test ID 定位，等待业务状态；内部函数仅辅助诊断，用户路径仍用实际输入。已有 Storybook 就复用目标 story，静态构建不算交互通过；跨页、真实后端和桌面宿主继续回应用。详细顺序见 [23](../23-browser-verification.md#4-一次完整验证的顺序)。

**验「刷新后保留筛选」，分开看选择和实际数据。** 选两值 → 切到缺一值的数据（仍选中，但没有对应行）→ 切回（等表格稳定，对应行恢复）。再走一轮明确清除，确认回来也不会复活旧选择。这个顺序在 [AG Grid 36.3 的官方示例](https://www.ag-grid.com/examples/filter-set-data-updates/preserve-previous-values/typescript/)实跑：2008 选 Algeria 和 Argentina，2004 只剩 Argentina 的行，Algeria 仍选中；切回 2008 两国的行回来，重复并清除 Algeria 后只回来 Argentina。2026-11-23 云端 Chrome 实跑。该行为是[可选功能](https://www.ag-grid.com/javascript-data-grid/filter-set-data-updates/#preserving-previous-values)，不开不算旧版缺陷。

**验证“用户尚未操作前不应触发（如 User Activation）”时，必须放在关闭 trace 的全新浏览器上下文：**
- **隔离写法**：对该测试文件单设 `test.use({ trace: 'off' })`，首次断言前不点击、不调用 `page.evaluate()`，直接从应用自身事件或外部回执断言“未触发”，随后再测点击正例。
- **观察者干扰根因**：Playwright 1.65.1 [Issue #44119](https://github.com/microsoft/playwright/issues/44119) 与[求值源码](https://github.com/microsoft/playwright/blob/v1.65.1/packages/playwright-core/src/server/chromium/crExecutionContext.ts#L59-L71)证实，开启含 snapshot 的 tracing 或普通脚本求值本身就会把页面激活态置为已激活（2026-11-22 核实）。

**确认实际构建，再分一次验收与持续回归。** VS Code 验未合入修改须选含改动的 `--dev` 检出，准备匹配 Electron／开发构建；默认已安装 Insiders（缺失才 Stable）不是该修改的证据。Next.js 仅改测试也以前置构建最新为条件，源码改动或切分支使产物过时就先重建。借的是入口核对方法，不照搬其他项目命令。

**生成器新增运行时输入时，分开验构建缓存键和精简检出。** 固定工具版本，在旧、新检出各只改同一输入，比较各自改动前后的键；再按两版输入清单各建稀疏副本，从原入口跑生成器，别用完整检出兜底。[cmux #51503 的固定对照](https://github.com/manaflow-ai/cmux/compare/d2801c92e5465196e94fb4d4ee3d77f5fe2ae240...f44e27ad0915190c8c368f69e866d5a882f93783)只给协议 JSON 加一行空白：旧键不变，候选键改变；按两版 `--inputs` 检出后，Bun 1.4.4 的生成器旧版缺文件退出 1，候选写出两个 TypeScript 文件并退出 0。仅验输入和生成器，未跑整包构建、缓存上传或 CI；候选核对时未合并。

**生成结果能显示出来，还要核消费者读到了什么。** release-please 的真实双标记配置能生成标题，17.6.0 却读不回；单组标记和已修库 17.11.2 对照通过，但当前 Action v5.0.0 仍打包旧库。复用[离线往返示例](../../experiments/release-title-roundtrip/README.md)，断言版本号与组件名，而非只验没有异常。依据为作者 10-30 复盘、官方固定产物及本仓 10-31 模块实跑；未执行远端发布。

### npm 包交付：安装实际 tarball，再验调用方

**修改 `exports`、`types`、`files`、构建或 CLI 入口时，验真正交给使用者的包。** 工作区引用可能读到发布包没有的文件；`npm link`、打包清单或 `--help` 成功，都不能代替承诺的 import、类型或 CLI 行为。普通内部逻辑改动继续原测试，不要求每次重新打包。

1. **先选对对象。** 调查已发布版本，就取报告中的明确版本，不用 main 重新构建来代答；验未发布改动，先读项目的 build、prepack 和打包约定。prepack 已负责构建就让 pack 触发一次，否则先执行项目要求的 build。
2. **在仓库外建独立消费者。** 先建**空的**绝对临时目录（`npm pack --pack-destination` 不自动建目录，缺目录报 `ENOENT`），再用 `npm pack --pack-destination "<临时目录>" --json`（或加 `"<包名>@<版本>"`）打包。若 `prepack` 往 stdout 打构建日志，npm 10 加 `--silent` 仍会混入日志破坏 JSON——直接取空目录唯一生成的 `*.tgz` 并核对构建产物（缺 `prepack` 且未先 `build` 时，`pack` 与 `install` 均静默退出 `0`）。随后在新目录初始化 `package.json` 并 `npm install "<tgz路径>" --no-audit --no-fund`，不从工作区直接导入。
3. **运行原承诺，再核失败来源。** 按真实消费者配置执行 CLI、import 或类型检查；声明问题保留 `skipLibCheck:false`，并在消费 `tsconfig.json` 显式设 `"types": []`（防 `tsc` 向上穿透加载祖先 `node_modules/@types` 误报），确认因目标诊断而非缺编译器失败。Node 22+ 原生支持 `require(esm)`，验旧版 CJS 兼容须切回目标 Node 主版本或核 `exports.require`；缺文件时对照 tgz 清单、安装文件与 lock 包身份保留完整诊断。

依赖与生命周期脚本沿任务已批准策略。只检查已发布包的声明时可用 `--ignore-scripts`；本地包依赖 prepack 生成产物时，跳过脚本会改变受测对象。实际运行需要生命周期脚本而当前不能执行，就保留该项未验，不以只安装成功交付。

委派时复用[本页起手提示](#第一步把目标和保留项填进这段任务)，把 UI 段换成上面三步；交回包版本、实际 tarball 与安装身份、命令与完整诊断，分开标注目标问题和未验项。

**真实包说明为什么不能只验 main。** Miniflare 的固定 beta 包能安装，但新读者的严格 TypeScript 消费者仍在已安装声明中报 `./shared` TS2307；tarball 中确实没有相应文件。读者没有关闭库检查来消除报错，保留其他诊断另列，因而能回答“这个发布包是否满足我的声明消费要求”。包验收失败，仍然完成了核查任务；不据此判断其运行时好坏。

**依据与复跑**：[npm pack](https://docs.npmjs.com/cli/v11/commands/npm-pack/)与[生命周期](https://docs.npmjs.com/cli/v11/using-npm/scripts/)，原核实 2026-11-05；[Miniflare 固定发布物与新读者结果](../../experiments/miniflare-release-consumer/README.md#新读者的真实包消费)（2026-11-08）；Windows／Node 22 外部公开包与 `prepack` stdout 复验见 [2026-12-12 跨模块实测](../research/2026-12-12-p1-cross-module-verification-guidance-trial.md#312-非-python-读者入口实测npm-tarball-隔离消费者原生-windows-node-v22232--npm-1098)。

## 失败后修实现，不把契约修没

元素改名就对照需求修定位；缺服务先核启动对象和可达性；数据串用或时序竞争用隔离夹具与原 trace 查顺序。新增 skip／fixme、删触发步骤、降低断言或不断加重试不能算修好；跳过及重试才过单列。旧预期确实过时，先写需求依据，再验新结果。缺的是产品判断，就给可比样品让使用者判断。

**🟡 检查器或预期可疑时，用应通过与应失败的最小样本走同一真实入口。** 正例通过，反例须因目标断言失败，而非启动错误；再按契约、版本核预期来源。SpiceScript 曾把不满足“结果应为空”的 `SELECT 1` 判为通过。已有检查够用就不加环节。

<a id="verify-reference-output"></a>

**参考实现也要对契约验一次；升级参考工具不算复验。** 把有争议的用例缩到能独立推导预期，再比较实际输出，留工具版本和源码标识。只替换受影响用例的参考结果，原产品回归继续跑。以 [Turso 的窗口聚合用例](https://github.com/tursodatabase/turso/issues/10906)为例，第 2 行应把空串、逗号和 `éa` 拼成 `,éa`。将原 SQL 的 `quote()` 换成 `hex()`，保留损坏的 UTF-8 字节：第 2 行应为 `2CC3A961`，两个发行版实际都是 `C3A961`。把输出写入文件后用 `diff -u expected actual` 验这组窗口，在 SQLite 用 `sqlite3 --version` 同时记版本和源码标识。

2026-11-22 Linux 实跑同一 SQL：SQLite 3.50.4 和 3.54.1 都退出 0、各错 6/8 行；构建 [SQLite 修复提交](https://github.com/sqlite/sqlite/commit/88c7cc0a27b338b17b011edf16a21b3e97f66899)（源码标识 `2f794cf18a…`）后 8/8 行匹配。此次验了参考输出，未运行 Turso 或 SpiceScript。

<a id="incremental-fresh-buildinfo"></a>

**怀疑 `tsc` 增量缓存漏报错时，无需先删共享缓存，直接换独立 `tsBuildInfoFile` 对比（务必补 `--noEmit` 或独立 `--outDir` 防覆写构建产物）：**
- **无损对照命令**：保持源码与编译选项不变，在 POSIX Shell 执行 `fresh=$(mktemp -d) && tsc -p . --noEmit --tsBuildInfoFile "$fresh/check.tsbuildinfo"`，在 Windows PowerShell 执行 `$fresh = Join-Path $env:TEMP ("tsc-" + [guid]::NewGuid().ToString("N")); npx tsc -p . --noEmit --tsBuildInfoFile (Join-Path $fresh 'check.tsbuildinfo')`。参考[官方选项说明](https://www.typescriptlang.org/tsconfig/tsBuildInfoFile.html)，仅适用 `tsc -p` 而非 `tsc -b`；要对照发射产物时把 `--noEmit` 改为 `--outDir "$fresh/out"`。
- **边界与反例**：① 复现 [TypeScript #65616](https://github.com/microsoft/TypeScript/issues/65616) 时旧增量缓存静默退出 `0`，换空白状态路径立即检出 `TS6133`/`TS6196`（2026-11-22 实测）；② 开了 `incremental` + `outDir` 时漏传 `--noEmit` 会直接覆写原 `dist/`；③ 未开 `incremental`/`composite` 时旧版 TS 4.x 会报 `TS5069`；④ 临时目录若位于含祖先 `node_modules/@types` 的路径下，消费 `tsconfig.json` 须设 `"types": []` 防类型穿透（详见 [2026-12-12 跨模块实测](../research/2026-12-12-p1-cross-module-verification-guidance-trial.md#313-非-python-读者入口实测tsc---tsbuildinfofile-无损对照与祖先-types-穿透原生-windows-ts-454--583)）。

### 自动清理导入／导出：报告归零后再跑原消费者

**已经在用自动修复时，先保留运行行为和公开接口，再清 lint；修复命令与复扫都成功，仍须运行原来的调用方。** `unused import`／`unused export` 是分析结论，不代表相同名字的局部绑定、别名或公共 API 都能删除。公开包的外部调用方可能不在当前分析图里，先确认允许收窄的范围；普通内部清理沿用现有测试，不另加一套门禁。

把下面几句加进实际清理任务：

```text
先跑受影响模块的原消费者，保留输出与允许移除的导出范围。
运行项目已有的自动修复，读实际 diff，分别核导入、局部绑定和公开导出。
再跑同一消费者及相关检查；报告归零但行为失败时，只修错误修改，保留仍成立的清理目标。
交回修前／自动修复后／最终修正后的结果；不要用 ignore、跳过或删调用方掩盖失败。
```

**生成 SDK 的例子说明为什么要分开验。** Ruff 0.17.3 在 OpenAI SDK 3.46.0 的一个模块副本中，因预先移除了 `__all__` 中的兼容别名，自动清理把仍用于类型联合的原名也删掉；修复退出 0，实际导入失败。把别名改成独立 import 后，本例消费者恢复；F821 也能发现这处未定义名字。原发布文件没有故障，预先删除导出本身已改变公共 API，不能把该局部修正推广成任意 SDK 的清理方案。

**未使用的导出也可能仍是必需的局部变量。** Knip 6.44.1 的公开复现中，`localOnly` 不被外部导入，却仍被本模块函数使用；自动修复删掉局部绑定后，复扫为空，原程序却抛 `ReferenceError`。保留解构绑定、仅单独导出仍需公开的名称，才能同时保住消费者输出与清理目标；只有确认外部不再需要该导出时才这样改。

**依据与复跑**：[Ruff 固定 SDK 与三组消费者](../../experiments/ruff-import-consumer/README.md)、[Knip 用户公开复现与局部修正](../../experiments/knip-workspace-entry/export-fix/README.md)，原实测均为 2026-11-05。2026-11-08 新读者照本节步骤在独立副本完成 Knip 修复，非读者复验三阶段消费者、复扫和最终导出契约通过；原调用方输出仍为 `44`。

## 怎样确认交付

报告写清：**最终提交／工作树差量；实际被测构建；命令、数量和结果；走过的路径与报告／截图；失败、跳过、未运行及恢复条件。** 构建、组件、真实后端、部署分别报告；部署成功盖不过同版本尚未解释的失败。现有浏览器入口有具体能力缺口时，再试 CLI、MCP 或诊断工具，保留原验收路径。

## 依据与实试

<a id="test-run-inclusion-evidence"></a>

### 测试名单、收集阶段和报告的反例

- **变更关联筛选漏跑与静默退出 `0`（`vitest related`）**：筛选或分片前先列必跑名单；`vitest related` 须显式加 `--passWithNoTests=false`。Monorepo 子包内改用 `git diff --name-only --relative` 传相对路径，防传仓根路径或 `tsconfig.json` 静默跑 `0` 项退出 `0`；改 `package.json` 等配置仍须核实测数。[Vitest 5.1.0 公开夹具](https://github.com/vitest-dev/vitest/issues/11917#issuecomment-6965855322)中 `vitest related data/value.txt --run` 退出 `0` 仅跑 2 项 Node 测试，漏掉 4 个 `?raw` 与 eager glob 用例（2026-11-21 复跑；见[静默零测实测](../research/2026-12-13-vitest-related-silent-zero-oss-trial.md)）。
- **收集报错恢复后 `--lf` 漏跑（`pytest --lf`）**：修好上一轮导入或收集错误后，必须按原报错文件路径显式执行 `python -m pytest -v <文件路径>`。[pytest #15398 夹具](https://github.com/pytest-dev/pytest/pull/15398)在 pytest 9.2.0 实测：先出 1 失败 + 1 收集错误，修好后 `--lf` 退出 `0` 却只重跑了那 1 个失败项并清空缓存，漏跑曾收集失败文件的 2 个用例（2026-11-23 复跑）。
- **报告过滤伪装成“0 用例执行”（Playwright `onlyFailures`）**：核对必跑名单时同时挂载完整 `{ outputFile: "full.json" }` 与排障用 `{ outputFile: "failures.json", onlyFailures: true }`；若显式设了 `onlyFailures: false` 仍为空，检查 CI 环境变量 `PLAYWRIGHT_JSON_ONLY_FAILURES=1` 或 `PLAYWRIGHT_JUNIT_ONLY_FAILURES=1` 是否覆盖了配置（见[官方 reporter 文档](https://playwright.dev/docs/test-reporters#report-only-failures)与[公开对照](https://github.com/qa-gary-parker/poc-playwright-reporter-size)，Playwright 1.65.1 实测）。

**分片 CI 先核输入齐不齐，再读合并报告。** 按同次 CI 的矩阵逐片核对产物（环境、分片编号）和原测试 job 的结果；缺片仍可合并排障，不作完整验收。Playwright 1.65.1 实跑：只交 1/2 仍合并退出 0；交两份同一个 1/2 的 blob，总数也能报 2，却只列出 A、不含 B。核实 2026-11-22：[官方漏片回归](https://github.com/microsoft/playwright/blob/v1.65.1/tests/playwright-test/reporter-blob.spec.ts#L360-L412)、[cBioPortal 保留分片退出并另查漏片的 CI 改动](https://github.com/cBioPortal/cbioportal-frontend/pull/5559)（其缺片检查按数量，不证明逐片配对）。

**摘要完整，不等于测试已经执行。** pytest-receptor 1.2.2 及固定 main 的实测中，收集期的 SyntaxError／ImportError 没有执行测试，compact 终端和完整、哈希有效的 JSONL 却都计为 `executed=1, failed=1`；已有一项被收集时，还会显示貌似合理的 `1 of 1 executed`。pytest 仍返回 exit 2、保留 collect 阶段，不是假绿。核交付数量时沿用原生输出与实际运行阶段，不把“已收集”写成“已执行”；[实测字段与原复现入口](../research/2026-11-01-pytest-receptor-counts.md)（2026-11-01；Linux／Python 3.12.14／pytest 9.1.1，未测模型收益）。

<a id="new-cli-feature-checks"></a>

**新增 CLI 能力实做（2026-11-23，Linux）**：

- **Node.js 新增超时开关**：[原改动](https://github.com/nodejs/node/pull/66138)、[固定发行版及其检查](https://github.com/nodejs/node/blob/v26.11.0/test/parallel/test-process-timeout.js)。用官方 v26.11.0 的 `node --process-timeout=1s -e '<脚本>'`：即时输出仍退出 0；待定时器、同步忙循环在输出就绪标记后均退出 124，标准错误分别指出仍活跃的定时器、当前执行栈。v26.10.0 拒绝新参数，不算旧缺陷。Electron [同类宿主的集成改动](https://github.com/electron/electron/commit/6bcbfc55a2755da1148a4fe28a20e3094d6b4280)曾出现参数已接受、看门狗却未启动。
- **Ruff 新增 TC010 修复动作**：非作者照本页取[官方夹具](https://github.com/astral-sh/ruff/blob/0.17.6/crates/ruff_linter/resources/test/fixtures/flake8_type_checking/TC010_2.py#L16)的运行时类型表达式，再补一条应保持不变的合法声明。对独立副本跑 `ruff check --isolated --no-cache --preview --target-version py312 --select TC010 --fix`：0.17.6 恰修一处且合法声明原字节不变，Python 3.12.14 加载并核过两项类型约束；0.17.5 或漏 `--preview` 的 0.17.6 均只报错不改文件。非读者重跑三组一致；[发布说明](https://github.com/astral-sh/ruff/releases/tag/0.17.6)列为预览，不替代完整上游测试或读者项目采用。

- [项目方法与实际入口](../07-workflows.md#2-标准节奏探索--计划--实现--提交-)、[Willison 的实际运行实践](https://simonwillison.net/guides/agentic-engineering-patterns/agentic-manual-testing/)；沿用 2026-10-25 选择，原文重核 10-26。
- [Playwright 用户可见行为](https://playwright.dev/docs/best-practices)、[Storybook 交互测试](https://storybook.js.org/docs/writing-tests/interaction-testing)、[healer](https://playwright.dev/docs/test-agents#-healer)与[Trace Viewer](https://playwright.dev/docs/trace-viewer)，核实 2026-10-26。[GitButler 按需 UI 修订](https://github.com/gitbutlerapp/gitbutler/commit/d44d5f6382a9c8719c0873ab3d9250c2c2661adf)说明可先查当前组件再开 story。
- [VS Code 固定 Skill](https://github.com/microsoft/vscode/blob/6ba33e0ca0954b1ca03607d016f4b90768b32732/.github/skills/validate-ui-scenario/SKILL.md)、[Next.js 构建前提](https://github.com/vercel/next.js/blob/f922205f9e860de24673269f81dea51e9e33b0cb/AGENTS.md#L73-L107)，核实 2026-10-28。本仓[并行检查候选](https://github.com/dbvv1/a1dbv/commit/144409dcd3e507520157d9e3a939c6ccd50f4218)同日核过被测提交、Linux 离线结果与发布内容。
- [Maka 组件续改](../23-browser-verification.md#先让真实组件接住续改再验完整应用)：旧候选同组 5 项失败，修后 82 项及 4 个 Chrome play 通过；假服务＋真实组件，真实后端／Electron 未验，MCP 未调用。[Memos 匿名页](../collaboration/local-jobs/A-MEMOS-BUILT-SMOKE-001.md#已完成范围)验浏览器路径、网络／SQLite 和实际导出 PNG，owner 写入未验。（2026-10-25 实试）。
- [SpiceScript 正反探针](https://github.com/spiceai/spiceai/pull/15674)、[Turso 原问题](https://github.com/tursodatabase/turso/issues/10906)及[定向修正](https://github.com/tursodatabase/turso/pull/10942)，核实 2026-10-28；[V2EX 使用反馈](https://www.v2ex.com/t/1248370)（重核 2026-10-26）。
