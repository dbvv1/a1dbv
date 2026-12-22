# 原生 Windows 跨模块真实任务验证 `docs/decisions/verification.md` 指引（2026-12-12）

> **三行结论**
> 1. 原版 [verification.md](../decisions/verification.md) 在原生 Windows（Python 3.13.5 / Node `v22.23.2`）复跑 7 组本仓跨模块套件与多批外部开源仓/包时暴露 **8 类真实跨 OS 失败**（含 `\x00` 异常差异、Windows 8.3 短路径致安全拦截漏检、Node ESM 裸盘符 `ERR_UNSUPPORTED_ESM_URL_SCHEME`、非 UTF-8 `gbk`/LF→CRLF 哈希漂移与单侧 `PYTHONIOENCODING` 管道崩溃、SQLite `WinError 32`、Git 对象库夹具耦合、`core.autocrlf=true`、`env -i` 剥离 `SYSTEMROOT` 触发 Node `ncrypto::CSPRNG` / WinSock2 `WinError 10106`）；另在 `experiments/mcp-tool-pinning-and-oauth-gate/` 的真实开源 MCP 语料重放中暴露原版 R35 离线门禁在公开配置与边界上 **25.0% 误报（4/16，含 `github/github-mcp-server` `${input:...}`）与 91.7% 绕过漏报（11/12）**（详见[MCP 门禁真实开源语料重放](2026-12-12-mcp-pinning-gate-real-oss-replay.md)）。
> 2. 将 **8 条跨 OS 验证规则（含适用与不适用边界）**、npm tarball / `tsc` / Git worktree 实操边界及 MCP 校准结论分别回写 `docs/decisions/{verification,long-tasks,planning-and-tests,migrations,permissions-and-hooks,context-management,upstream-contributions}.md` 与 `docs/{04-mcp,08-multi-agent,09-review-and-quality,10-security,15-task-playbooks,16-building-agents}.md` 后，7 组本仓跨模块套件、外部开源仓复跑与 MCP 28 份固化语料（0/16 误报、12/12 检出）在常规与 `python -O` 均全部转绿，仓级 4/4 门禁 0 错误。
> 3. **证据分层与未验证项**：本仓套件与自测属**样板自测**，上游仓/公开包与 12 份固化开源 MCP 快照属**外部公开仓库／包实测**，**他仓采用 = 0**；**独立外部盲评因本地 CLI 额度冷却未完成（状态：未评）**，Windows 无法执行 POSIX `mkfifo`/`killpg` 分支，在线 OAuth 2.1/CIMD 握手与跨模型互不泄题双臂实验均标为未验证。

---

## 1. 真实跨模块任务选型与范围

[docs/decisions/verification.md](../decisions/verification.md) 原先明确标注：本仓链接检查器与模板消费者测试仅在云端 POSIX（2026-11-04）跑过，“未测原生 Windows”；npm tarball 交付章节亦仅在云端 Linux 核过固定 beta 声明消费。本对照共选取 **7 组本仓已有真实失败证据、且读者在原生 Windows 本地可直接复现的跨模块验证任务** + **3 组独立外部公开仓库／npm 包边界检验任务**（含非 Python 的 Node/npm 入口，另补跑 1 组曾因短超时状态不明的 Hook 套件），不新造合成检查器：

- **任务 1（主对照）**：`scripts/check_repo.py` + `tests/test_check_repo.py` + 直接消费者 `tests/test_template_portability.py`（检查器实现、CLI 契约测试、模板可移植性消费者）。
- **任务 2（边界验证）**：`scripts/validate_relay.py` + `tests/test_validate_relay.py` + `templates/long-task/fixtures/`（隔离目录快照校验器、安全读拦截测试、长任务夹具）。
- **任务 3（规则 #6 反推纠偏）**：`scripts/prepare_git_delivery.py` + `tests/test_prepare_git_delivery.py`（Git 对象库交付检查器与树/提交夹具）。
- **任务 4（规则 #6 二次复用）**：`scripts/check_public.py --staged` + `tests/test_check_public.py`（公开仓库扫描器与暂存区索引夹具）。
- **任务 5（mock vs 真 POSIX 原语边界）**：`scripts/check_offline.py` + `tests/test_check_offline.py`（主离线验收入口）。
- **任务 6–7（离线实验套件扩展，暴露规则 #4/#5）**：`experiments/context-results-audit/test_p48_selection_replay.py` 与 `experiments/recovery-outcome/outcome_probe.py`。
- **任务 8（独立外部开源仓边界检验 #1，暴露规则 #7）**：上游 MIT 仓库 `bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（零第三方依赖 stdlib `unittest`，363 项测试）。
- **任务 9（独立外部开源仓边界检验 #2，校验规则 #7 不适用边界与 `entry-points` 陷阱）**：上游 BSD-3-Clause 仓库 `Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（1,253 项测试）。
- **任务 10（非 Python 读者入口实测：npm tarball 隔离消费者，Node `v22.23.2` / npm `10.9.8`）**：按 `docs/decisions/verification.md`「npm 包交付」三步在原生 Windows PowerShell 5.1 含空格独立目录实跑公开 MIT 包 `nanoid@5.1.5`、`@jridgewell/sourcemap-codec@1.5.0`（发布包 vs `jridgewell/sourcemap-codec@363fb9b` 源码直打）及 `prepack` stdout 探针。
- **补充核验（超时澄清）**：`tests/test_protect_paths.py` + `tests/test_protect_drive_case.py`（路径保护 Bash Hook 与 Windows 盘符大小写套件）与 `experiments/workflow-ablation/evaluator`。

---

## 2. 任务 1：改前基线 vs 改后指引实测

### 2.1 改前真实失败路径（原版指引未覆盖 Windows 路径与异常差异）

在原生 Windows（Python 3.13.5）直接运行：

```powershell
python -m unittest tests/test_check_repo.py tests/test_template_portability.py -v
```

基线实测 **6/22 失败**：
1. `test_invalid_link_targets_keep_json_error_contract`（utf-8 / gbk / ascii 3 个子用例）与 `test_invalid_targets_report_and_continue` 失败：Windows Python 3.13 对 `(path.parent / unquote("bad%00name.md")).resolve()` 未在 `is_relative_to(root.resolve())` 之前抛 `ValueError`，导致 `bad%00name.md` 被误判为 `link escapes repository` 而非 `invalid link target`。
2. `test_dependency_exclusion_keeps_project_inputs_and_similar_names` 失败：`scripts/check_repo.py` 用 `f"{relative}: ..."` 输出 Windows 反斜杠 `node_modules-guide\config.toml:`，破坏 POSIX 诊断路径契约。
3. `test_generic_minimal_bundle_in_empty_project`（直接消费者）失败：`tests/test_template_portability.py` 用 `str(p.relative_to(target))` 产生反斜杠，与 `GENERIC_FILES` 集合不匹配。

### 2.2 改前探索（Arm A）vs 改后按规则直达（Arm B）

| 维度 | Arm A（改前指引，独立隔离副本） | Arm B（改后 4 条规则，独立隔离副本） |
|---|---|---|
| 初始失败数 | 6/22（`test_check_repo` 5 + `test_template_portability` 1） | 6/22（同一基线副本） |
| 定位与返工 | 需逐条追查 Windows `Path.resolve()` NUL 行为、`relative` 诊断分隔符与消费者路径断言 | 直接命中规则 1（`\x00` 前置校验）与规则 2（`.as_posix()` 统一），0 次返工 |
| 修改文件 | `scripts/check_repo.py`、`tests/test_template_portability.py` | 同左 |
| 最终结果 | 22/22 OK（1.832s） | 22/22 OK（含 `python -O` 复验） |

> 边界说明：Arm A 与 Arm B 在同一会话完成，未做到独立双模型互不泄题；因此“0 返工”只证明规则可执行、可复现，不作为独立采纳率的统计证明。

---

## 3. 任务 2：用第二个真实跨模块任务验证规则边界

在原生 Windows 运行 `python -m unittest tests/test_validate_relay.py -v`，基线出现 **4 ERROR + 1 FAIL（共 18 用例）**：

1. **3 个 `InvalidInput: tree: path outside selected root: relay-input.txt` 错误**（`test_allowed_modification_deletion_and_no_change`、`test_cli_codes_and_no_payload_execution`、`test_readonly_modified_deleted_and_sibling_prefix_rejected`）：
   - 根因：`scripts/validate_relay.py` 的 `snapshot(root, allowed_paths)` 未先对 `root` 调用 `.resolve(strict=True)`。Windows `tempfile.TemporaryDirectory()` 返回 8.3 短路径（形如 `<TMP_SHORT>\...`），而 `path.resolve(strict=True)` 返回长路径，导致 `is_relative_to(root)` 必然失败。
   - 修复：在 `snapshot()` 入口统一 `root = Path(root).resolve(strict=True)`。
2. **1 个隐蔽安全测试隐患**（`test_unexpected_contents_are_never_opened`）：
   - 根因：测试里 `if path in (extra_input, extra_output): self.fail(...)` 拿已解析的长路径 `path` 去比未解析的 8.3 短路径 `extra_input`。这不仅让 `assertIn(self.inputs / "relay-input.txt", opened)` 失败，更严重的是**在 Windows 上即使代码真的违规打开了禁止文件，拦截判断也会静默失灵**。
   - 修复：将 `forbidden` 集合、`opened` 记录与断言两端统一 `.resolve()`。
3. **1 个平台原生缺失系统调用**（`test_input_symlink_nested_root_and_special_files`）：
   - 根因：Windows Python 的 `os` 模块没有 `os.mkfifo`，导致同用例前段的 symlink 与嵌套目录断言虽可执行却整体报 `AttributeError`。
   - 修复：保留 symlink 与嵌套目录断言在 Windows 上继续执行，仅将 FIFO 断言拆为 `@unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX mkfifo unavailable on Windows") def test_special_fifo_files_rejected(self)`，使未验边界透明可见。

修复后实跑结果：**19 项测试运行，18 通过 + 1 项显式跳过（`POSIX mkfifo unavailable on Windows`），0 FAIL，0 ERROR**（普通模式与 `python -O` 均一致）。

---

## 3.5 任务 3：用真实反例反推规则 #4 边界（`prepare_git_delivery`）

在原生 Windows 运行 `python -m unittest tests/test_prepare_git_delivery.py`，基线出现 **3/16 ERROR（27.817s）**，且此前读者测试记录（`docs/collaboration/local-jobs/A-GIT-DELIVERY-CLI-READER-20261104.md`）已将这 3 项归为“本机既有 fixture 限制（symlink、chmod mode、非 UTF-8 文件名）”而未运行：

1. `test_changes_include_delete_binary_modes_and_unusual_paths`：`OSError: [Errno 22] Invalid argument`（NTFS 拒绝含 `\t`、`\n` 的工作树文件名，且 `chmod(0o755)` 在 Windows 不生效）。
2. `test_mode_only_change_preserves_blob_identity`：`git commit` 退出码 1（Windows 上 `chmod(0o755)` 未改变 Git 索引模式，导致无变更可提交）。
3. `test_non_utf8_path_fails_explicitly_without_partial_output`：`UnicodeDecodeError`（Windows `open(bytes)` 拒绝 `b'bad-\xff'` 工作树文件名）。

**对规则 #4 的直接反推与纠偏**：如果机械套用初版规则 #4，这 3 条测试会被直接 `skipUnless` 跳过。但核查 `scripts/prepare_git_delivery.py` 源码可见，生产代码**根本不读工作树**，只经 `git ls-tree -z` 读取 Git 对象库。改用 `git hash-object -w --stdin` + `git mktree -z` + `git commit-tree`（以及 `git update-index --chmod=+x`）直接构造 Git 对象夹具，保留全部原断言不变，原生 Windows 实跑立即从 3 ERROR 转为 **16/16 OK（0 跳过）**。

### 3.6 二次复用验证（`scripts/check_public.py --staged` + `tests/test_check_public.py`）

将上述规则二次复用到另一套独立套件 `tests/test_check_public.py`（56 项测试）：
- **基线失败**：55 通过、1 错（`test_staged_ignores_ambient_git_redirect_and_preserves_path_bytes`，84.667s）：NTFS 拒绝工作树文件名 `'odd\nname with spaces.txt'` 抛 `OSError: [Errno 22]`。
- **二次复用暴露的两处 Git 索引细节（2 次返工、均 <1.5s 秒级定位）**：① `git update-index --add -z --index-info` 对 NUL 分隔行静默忽略（`-z` 仅适用 `--stdin`），导致 CLI 静默退出 0；② `git mktree -z` 后直接 `git read-tree` 触发 Windows Git 默认 `core.protectNTFS=true` 报退出码 128。改用单命令作用域 `git -c core.protectNTFS=false read-tree <tree>` 加载隔离夹具索引后，该用例立即通过（1.005s），整套 `tests/test_check_public.py` **56/56 通过（0 跳过）**。

### 3.7 补充核验：路径保护 Hook 套件原生 Windows 放宽超时全量实跑

此前 45 秒超时窗口截断了 `tests/test_protect_paths.py`（前 22 个点通过），导致该组核心 Hook 测试的原生 Windows 状态不明。放宽至 150 秒 / 120 秒实跑结果：
- `python -m unittest tests/test_protect_paths.py -v`：**34/34 通过（87.155s）**。
- `python -m unittest tests/test_protect_drive_case.py -v`：**8/8 通过（26.201s）**。
- 结论：两套路径保护 Hook 测试在原生 Windows（Git Bash + Python 3.13.5）上已全量通过，无需修改；此前失败仅是 45s 门限短于 Windows 上 34 次 Bash 子进程启动总耗时。

### 3.8 第三次复用验证：`scripts/check_offline.py` + `tests/test_check_offline.py`（mock vs 真实 OS 原语边界）

在原生 Windows 直接运行主离线验收入口的回归套件 `python -m unittest tests/test_check_offline.py`，基线出现 **3/24 ERROR（0.507s）**：
1. `test_process_output_is_inherited_and_timeout_kills_group`：`mock.patch.object(runner.os, 'killpg')` 报 `AttributeError: <module 'os' (frozen)> does not have the attribute 'killpg'`。该用例本质是纯 mock 单元测试，并非真实系统调用；按规则 #4 补 `create=True` 并对 `signal.SIGKILL` 做跨平台兜底后，Windows 上无需跳过即可实跑控制流断言。
2. `test_real_timeout_closes_same_group_child_descriptor` 与 `test_real_interrupt_closes_same_group_child_descriptor`：均依赖真实 POSIX 进程组原语（`os.mkfifo`、`os.killpg`、`os.getpgrp`），且 `scripts/check_offline.py` 自身 `preflight()` 已明确要求 POSIX。按规则 #4 对这两条加 `@unittest.skipUnless(hasattr(os, 'mkfifo') and hasattr(os, 'killpg') and hasattr(os, 'getpgrp'), ...)`（POSIX 下仍为 0 跳过，不破坏 `run_suite` 严格无跳过门禁）。
- **修后结果**：原生 Windows 普通与 `python -O` 均 **22 通过 + 2 显式跳过（POSIX 原语），0 失败，0 错误**。

### 3.9 第四次扩展验证：离线实验套件暴露的两类新边界（`context-results-audit` 与 `recovery-outcome`）

将检查范围扩展到 `scripts/check_offline.py` 纳入的 3 套离线实验测试，原生 Windows 基线立即暴露前 4 条规则未覆盖的两类跨 OS 缺陷：
1. `experiments/context-results-audit`（`test_p48_selection_replay.py`）：基线 **13/26 ERROR（0.015s）**，`Path.read_text()` 未传 `encoding='utf-8'` 在中文 Windows 默认走 `gbk` 抛 `UnicodeDecodeError`。补齐 `encoding='utf-8'` 后转为 **26/26 OK（0 跳过）**。
2. `experiments/recovery-outcome`（`outcome_probe.py`）：基线 **7 FAIL + 17 ERROR / 21 用例（3.955s）**，`with sqlite3.connect(...) as db:` 仅提交事务未关闭句柄，POSIX 允许删除已打开文件而掩盖泄漏，Windows `TemporaryDirectory` 清理直接抛 `PermissionError: [WinError 32]`。改为 `with closing(sqlite3.connect(...)) as db:` 搭配 `with db:` 后转为 **21/21 OK（0 跳过）**（普通与 `python -O` 均通过）。
- **结论**：以上两类实测失败已作为规则 #4/#5 补充回写 `docs/decisions/verification.md`，进一步证明“靠新真实套件验证边界”能持续抓出原指引盲区，而非重复验证已知规则。

### 3.10 独立外部开源仓库边界检验：`bottlepy/bottle@4bf4816`（暴露第 7 条规则）

为检验前 6 条规则在**非 `a1dbv-core` 仓库**的适用边界，2026-12-12 在隔离目录浅克隆公开 MIT 仓库 `https://github.com/bottlepy/bottle.git`（固定提交 `4bf4816ab20852a333c72a535b8b8579b4043522`，零第三方依赖，Python 3.13.5 原生 Windows）：

1. **基线实跑**（`python -m unittest discover -s test -t .`，耗时 0.295s）：**363 项测试中 6 FAIL**（`test_stpl.py` 的 `test_file` / `test_include` / `test_name` / `test_rebase` / `test_unicode_code` 与 `test_wsgi.py` 的 `test_view`），全部报错 `AssertionError: '...\n' != '...\r\n'`。
2. **根因与对前 6 条规则的反推**：核查仓库配置显示 `core.autocrlf=true` 且仓库无 `.gitattributes`。Windows Git 默认在检出时把 `test/views/*.tpl` 转为 CRLF，而测试按 LF 断言。**前 6 条规则完全未覆盖 Git 换行符检出污染**；若按旧规则直接去改模板实现或断言，就会误伤正常代码。
3. **验证结果**：仅对隔离副本执行 `git config core.autocrlf false` 并重检出工作树（零改生产与测试代码），6 条 CRLF 失败立即全部清零；重检出同秒内曾触发 `test_sendfile.py:test_ims` 的秒级 `mtime` 边界（`304 != 200`），2 秒后复跑 **363/363 OK（0.293s）**。此外 stderr 中的 `test_mime_gzip` 注释 `# File needs to be closed before it can be accessed on Windows` 亦印证规则 #5。
4. **证据边界**：本项属**外部公开仓库边界实测**（已用于补齐规则 #7），不代表外部项目已采用本指引（**他仓采用 = 0**）。

### 3.11 独立外部开源仓库边界检验 #2：`Python-Markdown/markdown@748c156`（规则 #7 反例与 `entry-points` 陷阱）

为防止把规则 #7 过度外推，2026-12-12 在隔离目录浅克隆公开 BSD-3-Clause 仓库 `https://github.com/Python-Markdown/markdown.git`（固定提交 `748c156fb811dea9da50731323959c139931e62a`，原生 Windows Python 3.13.5，`core.autocrlf=true` 且 `.gitattributes` 仅含 `linguist-vendored`、无 `eol=lf`）：

1. **裸源码直跑基线**（`python -m unittest discover -s tests`，2.841s）：**1,253 项中 430 ERROR + 113 skipped**，全部报 `ModuleNotFoundError: No module named 'toc'` 等内置扩展名。根因既非代码缺陷也非 Windows 差异，而是该包通过 `pyproject.toml` 注册 `importlib.metadata.entry_points(group='markdown.extensions')`，裸目录缺少 `.dist-info` 元数据。
2. **隔离 `.venv` 可编辑安装后复跑**：在仓外隔离 `.venv` 执行 `pip install -e .`（不改全局环境），430 处 `ModuleNotFoundError` 立即归零，仅余 1 处可选测试依赖缺失（`test_apis.py` 缺 `pyyaml`，1,164 项跑过 1,111 + 52 skip）；在同隔离 `.venv` 补装 `pyyaml` 后复跑：**1,253 项在 3.807s 内 0 FAIL / 0 ERROR（52 skipped）**。
3. **对规则 #7 的反例边界**：尽管本仓同样处于 `core.autocrlf=true` 且无 `eol=lf`，但因测试加载器自身归一化换行符，1,253 项测试出现 **0 处 CRLF 失败**。据此已在 `docs/decisions/verification.md` 规则 #7 明确写清“何时不必重检出”以及 `entry-points` 裸跑误报排查顺序。
4. **证据边界**：本项属**外部公开仓库边界实测**，**他仓采用 = 0**。

### 3.12 非 Python 读者入口实测：npm tarball 隔离消费者（原生 Windows, Node `v22.23.2` / npm `10.9.8`）

为检验本仓除 Python `unittest` 之外的真实读者入口，2026-12-12 在仓外含空格隔离目录（`pack out` / `consumer dir`）按 `docs/decisions/verification.md`「npm 包交付」三步原样执行（PowerShell 5.1，Node `v22.23.2`，npm `10.9.8`，零全局安装）：

1. **发布包正例（含空格路径 + scoped 包 + CLI `.bin`）**：
   - `npm pack nanoid@5.1.5 --pack-destination "<含空格目录>" --json`（2.86s，退出 `0`，`4,599` 字节，11 文件）与 `npm pack "@jridgewell/sourcemap-codec@1.5.0" --pack-destination "<含空格目录>" --json`（退出 `0`，`22,799` 字节；PowerShell 5.1 下含 `/` 的 scoped 包加或不加引号均未触发 splatting，仍建议统一加引号）。
   - 在独立消费者目录 `npm install "<tgz绝对路径>" --no-audit --no-fund` 均退出 `0`（0.79s / 0.48s）；`nanoid` 的 ESM `import`、子路径 `nanoid/non-secure`、`.\node_modules\.bin\nanoid.cmd`、`.\node_modules\.bin\nanoid` 与 `npx --no-install nanoid` 全部退出 `0`；`@jridgewell/sourcemap-codec` 的 ESM `import` 与 CJS `require` 均退出 `0`。
   - **Node 22 边界提醒**：ESM-only 的 `nanoid@5.1.5` 在 Node `v22.23.2` 下 `require('nanoid')` 因原生 `require(esm)` 也退出 `0`，但这**不能**证明该包在旧版 Node 的 CJS 消费者下可用。
2. **源码仓反例与 3 处指引盲区（`jridgewell/sourcemap-codec@363fb9bea57909bd49748d522478bd42b20fd57e`，MIT）**：
   - **盲区 A（`--pack-destination` 不自动建目录）**：目标目录未先创建时，`npm pack --pack-destination <不存在目录> --json` 立即退出 `-4058`（`ENOENT`）。
   - **盲区 B（缺 `prepack` 且未先 `build` 时双静默退出 `0`）**：该仓 `package.json` 含 `"files": ["dist"]` 与 `"prepublishOnly"` 但无 `"prepack"`。未构建直接 `npm pack` 退出 `0` 且静默打出 `4,017` 字节、`entryCount: 3`（零个 `dist/` 文件）的空壳 `.tgz`；隔离消费者 `npm install` 仍退出 `0`（0.44s），直到真实 `import` 才抛 `ERR_MODULE_NOT_FOUND`（退出 `1`）。另在原生 Windows 运行 `npm run build` 时，`tsc` 退出 `0`，但 `build:rollup`（`@rollup/plugin-typescript@8.3.0`）因 Windows 路径下未接管 `src\sourcemap-codec.ts` 报 `Unexpected token`（退出 `1`），反向印证“查已发布版本不拿 main 重建代答”。
   - **盲区 C（`prepack` 写 stdout 破坏 `--json`）**：在 `prepack` 打印单行日志的最小探针上，npm `10.9.8` 执行 `npm pack --pack-destination <dir> --json`（即使加 `--silent`）仍将该行拼在 JSON 数组之前，直接导致 `ConvertFrom-Json` 失败（`无效的 JSON 基元`）；可靠做法是建全新空目标目录并直接读取其中唯一新增的 `*.tgz`。
3. **回写与证据边界**：以上 4 项原生 Windows 边界已回写 `docs/decisions/verification.md`「npm 包交付」第 2–3 步与依据段；本项属**外部公开仓库／包边界实测**，**他仓采用 = 0**。

### 3.13 非 Python 读者入口实测：`tsc --tsBuildInfoFile` 无损对照与祖先 `@types` 穿透（原生 Windows, TS `4.5.4` / `5.8.3`）

2026-12-12 对 `docs/decisions/verification.md`「怀疑 `tsc` 增量缓存漏报错」一节原命令在原生 Windows PowerShell 5.1 实测，核对 `jridgewell/sourcemap-codec@363fb9b`（内置 `typescript@4.5.4`）及仓外隔离 `typescript@5.8.3` 夹具矩阵：

1. **未加 `--noEmit` 会覆写原 `dist/`（并非无损）**：在 `incremental: true` + `outDir: "./dist"` 配置下按原命令执行 `tsc -p . --tsBuildInfoFile <fresh>/check.tsbuildinfo`，原有 `dist/index.js`（哨兵首行 `// SENTINEL_EXISTING_BUILD`）被静默覆写为 `"use strict";`；补 `--noEmit`（或在 `composite: true` 需产文件时改用 `--outDir <fresh>/out`）后原 `dist/index.js` 保持未改、退出 `0` 且正常写出 `.tsbuildinfo`。
2. **未开 `incremental`/`composite` 的跨版本分叉**：在 `jridgewell/sourcemap-codec@363fb9b`（`tsconfig.build.json` 未开 `incremental`）上按原命令直跑，TS `4.5.4` 立即报 `error TS5069`（退出 `2`）；同配置在 TS `5.8.3` 下虽退出 `0` 但不生成 `check.tsbuildinfo`（须显式传 `--incremental` 才落盘）。
3. **隔离消费者穿透祖先 `node_modules/@types` 假报错**：在用户目录子树下的独立夹具中未设 `"types": []` 时，TS `5.8.3` 自动向上穿透 6 层加载了祖先 `node_modules/@types/node` 并报 5 条无关 `TS2792`（`Cannot find module 'undici-types'`，退出 `2`）；补 `"types": []` 后 5 条假报错立即归零（退出 `0`）。
4. **回写与证据边界**：已将 `--noEmit`/`--outDir`、PowerShell 5.1 等价命令、TS 4.5.4/5.8.3 分叉与 `"types": []` 隔离要点回写 `docs/decisions/verification.md`；本项属**外部公开仓库／工具实测**，**他仓采用 = 0**。

### 3.14 跨决策页实测：`long-tasks.md` Git worktree 与浅克隆基线核对（原生 Windows, Git `2.56.0`）

为检验 `docs/decisions/verification.md` 之外的第二条核心决策入口，2026-12-12 在仓外隔离目录用原生 Windows Git `2.56.0.windows.1` 构造 4 提交本地上游仓 + `file://` `--depth 1` 浅克隆，按 `docs/decisions/long-tasks.md` §2（L37–45）原样执行：

1. **祖先检查退出码 `128` vs `1`**：浅克隆中 `<必需SHA>` 未取到本地时，`git merge-base --is-ancestor <必需SHA> HEAD` 返回 **`128`**（`fatal: Not a valid commit name`）而非 `1`；仅在 `git fetch --depth 1 origin <必需SHA>` 使两端均在本地但缺中间父链时才返回 **`1`**。主树与关联 worktree 执行 `git rev-parse --is-shallow-repository` 均返回 `true`。
2. **另建隔离树不能复用已被占用的分支名**：对主树已检出的 `main` 执行 `git worktree add <目录> main` 退出 **`128`**（`already used by worktree`）；改用 `git worktree add --detach <目录> HEAD` 退出 `0`。
3. **关联 worktree 共享 `.git/config` 引发 Windows 跨树连锁变脏**：在干净关联 worktree 中执行 `git config core.autocrlf false` 直接改写了主树共享 `.git/config`（主树 `git config --local core.autocrlf` 变为 `false`），同时令该 CRLF 检出的干净 worktree 立即被 Git 判脏，导致 `git worktree remove` 退出 **`128`**（`contains modified or untracked files`）；未启用扩展前 `git config --worktree` 亦退出 `128`。先在主树执行 `git config extensions.worktreeConfig true` 后，再用 `git config --worktree core.autocrlf false` 才实现子树 `false`、主树仍保持 `true` 的真正隔离（均退出 `0`）。
4. **回写与证据边界**：已将上述 3 项边界回写 `docs/decisions/long-tasks.md` §2；本项属**本地 Git 原生工具行为实测**，**他仓采用 = 0**。

### 3.15 既有可运行试验原生 Windows 复跑：`experiments/release-title-roundtrip/`（Node `v22.23.2` / npm `10.9.8` / Git `2.56.0`）

为补齐本仓既有可运行试验在原生 Windows 的实跑核验（此前仅记录 Linux／Node.js 24.22.1 且仅给 Bash 脚本），2026-12-12 在仓外隔离目录按 `experiments/release-title-roundtrip/README.md` 复跑公开上游 `googleapis/release-please-action@v5.0.0`（`45996ed1f6d02564a971a2fa1b5860e934307cf7`）与 `release-please@17.6.0` / `17.11.2`（均 `--ignore-scripts --no-audit --no-fund --save-exact`）：

1. **版本门槛与脚本实跑**：在 Node `v22.23.2`（无需 Node 24）与 PowerShell 5.1 下，`node --test experiments/release-title-roundtrip/test.cjs` **4/4 通过（0 失败，433.7ms，退出 `0`）**；`node experiments/release-title-roundtrip/run.cjs ...` 退出 **`1`**（符合预期），6 项用例中仅 `17.6.0` 的 `author-original-two-markers` 返 `decoded: null`（`roundTripFailures: 1`），其余 5 项全通过，`matchingTitleImplementationSha256` 为 `dfcc96f34f2956d2cec538fe02fdc7c8bf2ae971b23dc954381aadec52b4c548`（5,094 字符逐字一致）。
2. **`core.autocrlf=true` 边界核实**：隔离克隆的 `action` 仓 `core.autocrlf=true` 且无 `.gitattributes`，`dist/index.js` 整文件含 CRLF，但因原 Git blob 已混合换行符，Git 检出时未将 123 行标题实现段转为 CRLF（`bSliceCRCount: 0`），故逐字比对与 Linux 完全一致，无需额外重检出；另 `stderr` 的 `${scope}` 缺失警告在 Windows 默认控制台下仅影响前导符号显示，不破坏 `stdout` JSON。
3. **回写与证据边界**：已将 Node.js 22+ 实跑版本、PowerShell 5.1 等价命令与 `core.autocrlf` 实测说明回写 `experiments/release-title-roundtrip/README.md`；本项属**外部公开仓库／npm 包边界实测**，**他仓采用 = 0**。

### 3.16 跨决策页既有试验原生 Windows 复跑与修补：`planning-and-tests.md` → `experiments/replay_oil_ui_css.py`

按 R85 总审意见核验 `docs/decisions/planning-and-tests.md` L74–80 入口，2026-12-12 在仓外隔离目录克隆公开上游 `oil-oil/oil-ui`（固定提交 `7002e1a3b3e3bc19d4159e2a37917456dafd5ad4`，MIT，原生 Windows Python 3.13.5 / Node `v22.23.2` / Git `2.56.0`）：

1. **改前原样实跑基线（真实失败）**：直接执行 `python experiments/replay_oil_ui_css.py <oil-ui-checkout>` 在 L72（`red-tests.txt`，运行负向回归 `unittest`）崩溃退出 **`1`**（1.48s）：子进程在 Windows 非 UTF-8 区域下以 GBK 写出中文错误（`找不到本地资源`，首字节 `0xd5`），父进程 `subprocess.run(..., text=True, encoding="utf-8")` 在 `_readerthread` 抛 `UnicodeDecodeError`，导致 `result.stderr` 变为 `None` 并在 L31 报 `TypeError: can only concatenate str (not "NoneType") to str`。
2. **根因与最小修复**：`run()` 仅在父进程侧声明 `encoding="utf-8"` 却未向子进程传 `PYTHONUTF8=1` 与 `PYTHONIOENCODING=utf-8`（亦未设 `errors="replace"`）；同时 L67 `output.read_text()` 漏 `encoding="utf-8"`，且 `EXCLUDED` 在原生 Windows 下仍硬排除 `test_native_windows_resource_paths_accept_slashes_and_reserved_characters`。修补后并新增回归用例 `tests/test_replay_oil_ui_css.py`（普通与 `python -O`）。
3. **改后实跑验证**：原生 Windows 不需外部手动设环境变量直接运行 `python experiments/replay_oil_ui_css.py <oil-ui-checkout>` 退出 **`0`**，完整走通基线复现 → 5 项负向回归红灯 → 补丁应用 → **59/59 非浏览器测试通过**（含原跳过的 Windows 资源路径测试；仅 3 项浏览器测试仍标未运行）→ 5 项 CLI 验收通过。
4. **回写与证据边界**：已回写 `experiments/replay_oil_ui_css.py`、`tests/test_replay_oil_ui_css.py`、`docs/decisions/planning-and-tests.md` 与 `docs/research/2026-10-23-real-coding-demo.md`；本项属**外部公开仓库边界实测**，3 项浏览器视觉/交互测试仍未运行，**他仓采用 = 0**。

### 3.17 跨决策页实测：`migrations.md` ESLint 9→10 配置查找与 Windows 路径边界（Node `v22.23.2`）

为检验第四篇核心决策页 `docs/decisions/migrations.md`（L46–48，此前仅在 Linux／Node 24.22.3 实跑），2026-12-12 在仓外隔离目录安装公开正式包 `eslint@9.39.4`（86 包）与 `eslint@10.0.0`（69 包，`engines.node: ^20.19.0 || ^22.13.0 || >=24`，禁用安装脚本），在原生 Windows PowerShell 5.1／Node `v22.23.2` 复跑 `lookup-from-file` 与绝对路径子包范围夹具：

1. **Linux 矩阵在原生 Windows 完全复现**：`v9` 默认 `subdir/code.js` 为 `error`／退出 `1`，加 `--flag v10_config_lookup_from_file` 与 `v10` 默认均为 `warn`／退出 `0`，`v10 --config ./eslint.config.js`（及 `.\eslint.config.js` + `subdir\code.js`）均恢复 `error`／退出 `1`；双向 Windows 绝对路径（`C:\...`）在根目录为 `error`／退出 `1`（`--print-config` 返回 `no-unused-vars: [2]`），切到 `subdir` 为 `warn`／退出 `0`（返回 `[1]`）。
2. **实跑暴露 2 项读者实操陷阱**：
   - **`--print-config` 参数顺序**：`eslint --print-config --config ./eslint.config.js subdir/code.js` 立即报错 `Value for 'print-config' of type 'path::String' required.`（退出 `2`）；必须把 `--config <路径>` 放在 `--print-config <文件>` 之前才返回预期 JSON（退出 `0`）。
   - **Windows CLI 参数 vs 配置 `files` glob 分隔符分界**：CLI 参数传反斜杠正常匹配（`error`／退出 `1`），但 flat config 内写 `files: ["subdir\\*.js"]` 在 Windows 根目录静默失配并回落为 `warn`／退出 `0`，必须写 POSIX `/`（`subdir/*.js`）。
3. **回写与证据边界**：已将上述 2 项边界与原生 Windows Node 22.23.2 实跑核实回写 `docs/decisions/migrations.md` L46–48；本项属**外部公开 npm 包边界实测**，**他仓采用 = 0**。

### 3.18 跨决策页实测：`instruction-files.md` 与 `experiments/instruction-file-lint/` 原生 Windows 复跑（CPython 3.13.5 / `uv 0.11.7`）

按 R89 总审意见补核 `docs/decisions/instruction-files.md` L100 与 `experiments/instruction-file-lint/`（此前标注“macOS、Windows 与远端 CI 尚未核验”），2026-12-12 在原生 Windows PowerShell 5.1 清洁环境（不设 `PYTHONUTF8` / `PYTHONIOENCODING`）实跑两项既有入口：

1. **离线加载边界核查脚本（样板自测）**：`python` 与 `python -O` 直跑 `experiments/harness-tax-and-loading-audit/check_harness_and_loading.py --selftest --audit-repo .` 均退出 `0`（`9/9 passed`，本仓 `AGENTS.md=10467B`、`CLAUDE.md=4368B`）。
2. **外部公开仓库 `openintelligence-labs/agents-md-lint@9f852cf`（前后对照）**：在仓外隔离目录分别用 Python 3.13.5 `venv` 与 `uv 0.11.7`（CPython 3.14.9）实跑改前原版与打上 `experiments/instruction-file-lint/change.patch` 的候选版：
   - **改前原版**：`pytest` **48/48 通过**（8.34s）；本仓 `AGENTS.md` 6 引用／0 报警（退出 `0`）；`CLAUDE.md` 20 引用／4 误报（退出 `1`）；不存在路径退出 `0`（stderr 提示无文件）；仓根直跑 `uv tool run --from ...` 复现相同结果。
   - **打补丁后**：`pytest` **60/60 通过**（3.13.5 用时 10.93s、3.14.9 用时 11.27s），`ruff check .` 与 `ruff format --check src tests`（7 文件）全过；`AGENTS.md` 仍 6/0（退出 `0`），`CLAUDE.md` 降至 17/1（仍退出 `1`），不存在路径改为退出 `2`，上游自身无指令目录仍为 0 文件 no-op 退出 `0`。
   - **原生 Windows 输出编码边界**：PowerShell 5.1 非 UTF-8 区域不设 `PYTHONUTF8=1` 时，纯文本 stdout 的中文路径占位符（`<领域>`）与 `—` 按 CP936 写出会在 UTF-8 采集端乱码；改用 `--json`（`\uXXXX` ASCII 转义）或先设 `$env:PYTHONUTF8 = '1'` 可避免。
3. **回写与证据边界**：已将原生 Windows 复跑核实与输出编码边界回写 `experiments/instruction-file-lint/README.md`；macOS、hosted 远端 CI 与闭源 CLI 在线运行仍标**未验证**，**他仓采用 = 0**。

### 3.19 跨决策页实测：`migrations.md` `cattrs` 三 wheel 复跑脚本（`replay_posix.sh`）原生 Windows Git Bash 排障与端到端复验

按 R89 总审意见核验 `docs/decisions/migrations.md` L98–104 入口 `bash artifacts/A-MIGRATION-CATTRS-DECIMAL-READER-20261114/replay_posix.sh`（此前仅在 Linux CPython 3.12.14 复跑），2026-12-12 在原生 Windows（Git Bash + CPython 3.12.15 + `uv 0.11.7`，清洁环境不设 `PYTHONUTF8`/`PYTHONIOENCODING`）前后对照实跑公开上游 `python-attrs/cattrs`（`e9239b70` 基线 vs `2e883761` 旧 PR vs 整合树）：

1. **改前原样实跑（真实失败 1）**：直跑 `replay_posix.sh` 在 L34（`HISTORY.md` 内联补丁）崩溃退出 **`1`**：`p.read_text()` 未传 `encoding="utf-8"`，在 Windows GBK 区域报 `UnicodeDecodeError: 'gbk' codec can't decode byte 0x93 in position 38425`（直接复现了本轮回写 `verification.md` 的规则 #4）。
2. **修复过程中暴露的另外 3 项跨平台缺陷与 1 项环境边界**：
   - **L62 `uv venv --python "$(command -v "$python")"`（真实失败 2，退出 `2`）**：Git Bash 下 `command -v python3.12` 返回不带 `.exe` 的路径，被 `uv venv` 拒收（`No interpreter found at path`）；改为由 Python 自身输出 `sys.executable` 并去 `\r` 后两侧通用。
   - **L47 `mapfile -t deps` 与 L67 哈希**：Windows Python stdout 含 `\r\n`，补 `tr -d '\r'` 防 `k==v\r` 污染 `uv pip install` 与 `builds.tsv`。
   - **L63/L84 `venv-$tree/bin/python`**：新增 `venv_python()` 兼容 POSIX `bin/python` 与 Windows `Scripts/python.exe`。
   - **Windows `%TEMP%` 瞬时锁边界**：首次通过三包安装时在 `venv-candidate` 遇到 `uv-trampoline-*.exe` 的 PE 资源更新锁（`os error -2147024786`，安全软件瞬时扫描竞态），重试即通过。
3. **改后端到端实跑通过（32.63s，退出 `0`）**：完整构建 3 个独立 wheel（`base` 与 `integrated` 在浅拉取下同为 `cattrs==0.1.dev15`，印证正文“不能仅按开发版本号区分构建”）并在 3 个隔离 venv 完成全部 6 组 pytest 验收：
   - `base-decimal`: exit `1`（22 failed, 2 passed）；`base-deque`: exit `0`（11 passed）
   - `candidate-decimal`: exit `0`（24 passed）；`candidate-deque`: exit `1`（6 failed, 5 passed）
   - `integrated-decimal`: exit `0`（24 passed）；`integrated-deque`: exit `0`（11 passed）
4. **回写与证据边界**：已最小修补 `artifacts/A-MIGRATION-CATTRS-DECIMAL-READER-20261114/replay_posix.sh`（保持 POSIX 兼容并过 `bash -n`）并回写 `docs/decisions/migrations.md` L104；本项属**外部公开仓库三包发布实测**，**他仓采用 = 0**。

### 3.20 跨决策页实测：`skills-and-plugins.md` TanStack Router 传递依赖 Skill 读取（真实 `pnpm 11.21.0` + `npm 10.9.8` / Node `v22.23.2`）

为核验第五篇核心决策页 `docs/decisions/skills-and-plugins.md` L91–144（此前标注“真实 pnpm 安装未独立复验”且未测原生 Windows），2026-12-12 在仓外隔离目录分别以真实 `npm 10.9.8` 与 `pnpm 11.21.0` 安装公开包 `@tanstack/react-router@1.171.0`（解析传递依赖 `@tanstack/router-core@1.172.0`，均加 `--ignore-scripts`）并实跑正文 `createRequire(routerPkg)` 读取入口：

1. **真实 `pnpm 11.21.0` 严格无顶层提升布局实证**：`node_modules/@tanstack/router-core` 不存在（`False`），`pnpm list @tanstack/react-router @tanstack/router-core` 默认深度仅列出 1 个包，加 `--depth Infinity` 才显示 `@tanstack/router-core@1.172.0`（2 包）；正文 Node 脚本经 `createRequire(routerPkg)` 准确解析到 `node_modules/.pnpm/@tanstack+router-core@1.172.0/node_modules/@tanstack/router-core/package.json`，退出 `0` 并完整读出 `skills/router-core/search-params/SKILL.md`（9,210 字节）。
2. **真实 `npm 10.9.8` 与空目录实证**：Git Bash（`<<'NODE'`）与 PowerShell 5.1（`@' ... '@ | node --input-type=commonjs`）在安装目录均退出 `0` 读出 9,210 字节，空目录均退出 `2`。
3. **新暴露的原生 Windows PowerShell 5.1 边界**：PowerShell 5.1 不支持 `<<'NODE'` heredoc；改用管道将含中文提示的字符串送入 `node.exe` stdin 时，若未先切换 UTF-8 输出编码，PowerShell 5.1 按 OEM/CP936 写出导致 `node` 收到乱码 `????????????`（Git Bash `<<'NODE'` 原样保留 UTF-8 中文报错）。
4. **回写与证据边界**：已将真实 `pnpm 11.21.0` / `npm 10.9.8` 原生 Windows 复验与 PowerShell 5.1 编码边界回写 `docs/decisions/skills-and-plugins.md` L144；本项属**外部公开 npm/pnpm 包实测**，自动触发与模型收益仍标**未测**，**他仓采用 = 0**。

### 3.21 跨决策页与既有实验原生 Windows 复测：`permissions-and-hooks.md` 路径 Hook、`agent-budget-circuit-breaker` 与 `pnpm-skill-distribution` 边界

2026-12-12 在原生 Windows 清洁环境（显式清空 `PYTHONUTF8` 与 `PYTHONIOENCODING`，CPython `3.13.5`、Git Bash、PowerShell 5.1）复核剩余高风险可执行入口：

1. **`docs/decisions/permissions-and-hooks.md` L113 → `templates/generic/.claude/hooks/protect-paths.sh`**：
   - **既有合成回归**：`tests/test_protect_paths.py` **34/34 通过**（83.18s），`tests/test_protect_drive_case.py` **8/8 通过**（32.01s），合计 42/42。
   - **清洁环境直跑暴露的两项真实原生 Windows 边界**（隔离目录复测 shipped `protected-paths.txt` CRLF 副本，Git Bash 默认无 `jq` 回退至 `python3`）：
     1. **原始 UTF-8 非 ASCII 路径失败放行**：`tests/test_protect_paths.py` 夹具显式注入了 `PYTHONIOENCODING=utf-8` 掩盖了该问题；清洁环境向 Hook 传入未转义 UTF-8 路径（`dist/文件.txt`、`.env.中文`）时，`python3` 按 CP936 读 stdin 导致控制字符校验失败并退出 `1`（`protect-paths: 无效文件路径`），在默认 fail-open 策略下无法拦截（ASCII 转义 `\uXXXX` 输入正常退出 `0` 并 `deny`）。
     2. **Git Bash `/c/...` 与 Windows `C:\...` 路径混用静默绕过**：当 `CLAUDE_PROJECT_DIR` 未设（回退 Git Bash `pwd` 返回 `/c/...`）且 `file_path` 为 `C:\...\.git\config` 或 `C:\...\.github\workflows\ci.yml`，或反向 `CLAUDE_PROJECT_DIR=C:\...` 搭配 `/c/...` `file_path`/`cwd` 时，前缀比较失配并静默退出 `0`（不输出 `deny`/`ask`）。
   - **处理边界**：因 `test_template_copies_identical` 要求 `templates/generic` 与 `domains/game-dev/{unity,unreal}` 副本逐字节一致，且本轮范围不改 `domains/game-dev`，故未修改脚本，已将上述两项真实边界与规避方式（装 `jq`/设 `PYTHONIOENCODING=utf-8`、统一盘符路径格式或改用 WSL2）直接回写 `docs/decisions/permissions-and-hooks.md` L151。
2. **`experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py`**：
   - 清洁环境 `--selftest`（普通与 `-O`）均 **20/20 通过**（0.61s）；`replay-public` 重放 16 条真实公开 SWE-bench Verified 轨迹（`tarsur385/swebench-verified-trajectories`）退出 `0`，完整复现 `r39_baseline_default` → `calibrated_default`（Resolved FPR `1/9 (11.1%)` → `0/9 (0.0%)`，Runaway TPR `2/2 (100.0%)`，节省 `$4.858/$5.204 (93.3%)`，`uncached_015` Resolved FPR `3/9 (33.3%)` → `0/9 (0.0%)`）；`demo-synthetic` 退出 `0`（Runaway L3 step 6/18 省 `$43.68`，Healthy 14/14 0 误杀）。已回写其 `README.md`。
3. **`experiments/pnpm-skill-distribution/` 边界确认**：
   - 本机 `pnpm --version` 为 `11.21.0`（`pnpm help` 无 `skill` 子命令），低于引入 Agent Skills 所需的 `pnpm@12.11.0`，故其 `README.md`“未验证 Windows/macOS”声明继续原样保留，不冒充已验证。

### 3.22 跨决策页实测：`upstream-contributions.md` 无损预检与 `git merge-tree`（原生 Windows Git `2.56.0.windows.1` / PowerShell 5.1）

为核验第七篇核心决策页 `docs/decisions/upstream-contributions.md` L52–69（此前仅在 Linux Git `2.56.1` 复跑），2026-12-12 在原生 Windows Git `2.56.0.windows.1` + PowerShell 5.1 下，分别对隔离合成仓（含内容冲突、删改冲突、中文路径 `文档/说明.md` 与 CRLF 分支）及公开仓 `openintelligence-labs/agents-md-lint@9f852cf5b970cd9f283a61ef4ae6308cb4aeb047`（应用真实 `experiments/instruction-file-lint/change.patch` 后上游同文件推进）实跑正文无损预检命令：

1. **公开仓真实补丁无损预检实证**：`-c core.autocrlf=false` 清洁克隆下，`git diff --check upstream-main...HEAD` 退出 `0`（`5 files changed, 117 insertions(+), 2 deletions(-)`），干净合入 `git merge-tree` 退出 `0`；上游修改 `src/agents_md_lint/cli.py` 后，`git merge-tree --write-tree --name-only --no-messages` 退出 `1` 并列出 `src/agents_md_lint/cli.py`、`--quiet` 退出 `1`，且 `git status --short` 全程为空（工作树零污染）。
2. **新暴露的三项原生 Windows 实操边界**：
   - **非 ASCII 冲突路径八进制转义**：单对 `git merge-tree --write-tree --name-only --no-messages` 默认输出 `"\346\226\207\346\241\243/\350\257\264\346\230\216.md"`，须加 `-c core.quotepath=false` 或 `-z` 才输出原样 UTF-8 `文档/说明.md`。
   - **`--stdin` 与 PowerShell 5.1 NUL 解析**：Git `2.56.0.windows.1` 自动剥离 `--stdin` 的 `\r\n` 并隐含 `-z` 输出原样 UTF-8，但 PowerShell 5.1 若按换行切分输出会把两对结果折叠为 1 行（`NO_NUL_SPLIT_LINES=1`），须按 `[char]0` 双 NUL 切记录、单 NUL 切字段。
   - **`git diff --check` 拦截 Windows CRLF 污染**：默认 `core.autocrlf=true` 检出后若中途切 `false` 再提交，13 个文件全部带入 CRLF（`1141+/1141-`），`git diff --check upstream-main...HEAD` 立即退出 `2` 报 `trailing whitespace.`，有效拦下误交。
3. **回写与证据边界**：已回写 `docs/decisions/upstream-contributions.md` L68；本项属**本地模拟上游分支与公开仓补丁实测**（未向远端发 PR），**他仓采用 = 0**。

### 3.23 跨决策页实测与修补：`codex-overengineering.md` L69 配置导出回归（原生 Windows 清洁环境）

为核验第八篇核心决策页 `docs/decisions/codex-overengineering.md` L69 推荐的读者验收入口 `python -m unittest discover -s tests -p test_config_export.py -v`，2026-12-12 在原生 Windows 清洁环境（显式清空 `PYTHONUTF8`/`PYTHONIOENCODING`，CPython `3.13.5` + Git Bash）实跑并修补：

1. **改前真实失败**：原样执行在 0.253s 内全线报错（`Ran 25 tests — FAILED (errors=50)`，普通与 `-O` 均退出 `1`）。根因 ①：`tests/test_config_export.py` L39/L80 硬编码 `"/bin/bash"`，未复用本仓已有的 `tests/hook_test_support.resolve_bash()`；修补后再跑 24/25 通过，暴露根因 ②：`test_no_default_source_and_no_python_fails_closed` 触发 `TypeError: can only concatenate str (not "NoneType") to str`，因 `scripts/export-ai-config.sh` L5 向 stderr 输出原始 UTF-8 中文报错而 `run_export()` 传 `text=True` 未设 `encoding="utf-8", errors="replace"`，导致 Windows CP936 读线程异常把 `result.stderr` 置为 `None`。
2. **改后实跑验收**：复用 `hook_test_support.resolve_bash()` 并为 `run_export()` 显式指定 `encoding="utf-8", errors="replace"`（生产脚本 `export_ai_config.py` / `export-ai-config.sh` 零改动）后，清洁环境普通模式（35.235s）与 `-O` 模式（35.287s）均 **25/25 通过（退出 `0`）**。
3. **回写与证据边界**：已修补 `tests/test_config_export.py` 并更新 `docs/decisions/codex-overengineering.md` L82（同步修正旧文 `21 项回归` 为 `25 项回归` 并注明需 Git Bash 与允许符号链接的 Windows 环境）；本项属**本仓样板自测**，**他仓采用 = 0**。

### 3.24 跨决策页与外部公开仓实测：`experiments/testmon-outer-coverage/` 原生 Windows 复跑与剩余单测清查

为补齐 `docs/decisions/codex-overengineering.md` L22 链入的 `experiments/testmon-outer-coverage/README.md` L34（此前明确标出“命令未在原生 Windows 实跑”）并清查 `tests/` 剩余通用 AI Coding 单测，2026-12-12 在原生 Windows PowerShell 5.1 清洁环境（清空 `PYTHONUTF8`/`PYTHONIOENCODING`）实跑：

1. **外部公开仓 `tarpas/pytest-testmon@6a7fa71d06e47f54f6c0e3c6f52f0f0fe230d349` 原生 Windows 复跑**：
   - **入口失败路径**：原指引 L37 写死 `py -3.11 -m venv ../venv`，在本机未向 Python Launcher 注册 3.11 时直接退出 `103`（`No suitable Python runtime found`）。
   - **改用 `uv` 复跑验收**：`git apply --check` / `--index ../current-main.patch` 均退出 `0`，`git write-tree` 精确命中 `468804f7017eda3415bf425907372796de90cc19`；用 `uv venv --python 3.11 --seed ../venv`（CPython `3.11.15`）安装 `pytest==8.3.5` / `coverage==7.8.2` / `pytest-cov==6.2.1` / `pytest-xdist==3.8.0` + `-e .` 后，执行 30 项定向回归命令在 **22.08s 内 30 passed（退出 `0`，全流程 38.09s）**。
   - **回写与未验边界**：已将 `py -3.11` 退出 `103` 的 `uv` 替代命令与 30/30 实跑结果回写 `experiments/testmon-outer-coverage/README.md` L34 与 `docs/decisions/codex-overengineering.md` L22；原生 Windows 下的完整套件与 Python 3.14／3.15 仍标明未实跑。本项属**外部公开仓实测**，**他仓采用 = 0**。
2. **本仓 `tests/` 剩余 5 套单测清洁环境清查**：
   - **3 套通过**：`test_validate_task.py`（退出 `0`，2.04s）、`test_execution_snapshot.py`（退出 `0`，1.40s）、`test_hook_test_support.py`（退出 `0`，2.75s，13 项中 1 项跳过）。
   - **2 套真实失败（如实保留，不隐藏）**：`test_template_overlay.py`（退出 `1`，21.39s，14 项 4 失败：`test_windows_path_syntax_is_rejected_before_any_write` 在 `unity`/`unreal` 域触发 `UNEXPECTED_MKDIR`，属游戏开发模板安装脚本边界，通用 AI Coding 范围未越界修改）；`test_absorption_batch.py`（退出 `1`，6.01s，73 项 72 错 1 跳过：`frozen_git_object_unavailable`，因 `experiments/absorption/runs/20261022-smoke-v1/run_batch.py` L124 依赖的冻结 Git 对象不在当前本地副本历史中）。

### 3.25 外部公开包实测：`experiments/opensrc-ref-integrity/npm-source/` 原生 Windows PowerShell 5.1 复跑

为核验 `docs/decisions/codex-overengineering.md` L82 链入的 `experiments/opensrc-ref-integrity/` 依赖取源路线，2026-12-12 在原生 Windows PowerShell 5.1 清洁环境实测（本机未安装 Rust/Cargo，故 `opensrc-ref-integrity/README.md` 的 Cargo 单测保持未验证；Node `v22.23.2` / npm `10.9.8` / GNU tar `1.35` 具备完整条件，实跑 `npm-source/README.md` 全矩阵，总耗时 8.85s）：

1. **真实公开包 `next-auth@5.0.0-beta.31` 矩阵吻合**：在线与热缓存 `--offline` `npm pack` 均退出 `0`，产出的 `next-auth-5.0.0-beta.31.tgz` 为 **53,378 字节**、475 项、118 个 `src/` 文件，归档 SHA512（`sha512-1OBgCKPzo+S7UWWMp3xgvGvIJ0OpV7B3vR4ZDRqD9a4Ch+OT6dakLXG9ivhtmIWVa71nTSXattOHyCg8sNi8/Q==`）与 `package/src/index.ts` SHA256（`d2a47ec303cf0bafed36a094f051acef40f94266218e77313ed3c38e16b6521a`）逐字节一致；冷缓存 `--offline` 报 `ENOTCACHED`（退出 `1`），不存在精确版本报 `ETARGET`（退出 `-1`），空目录无参 `npm pack` 报 `ENOENT`（`errno -4058`，退出 `-1`，不同于 Linux `254`）。
2. **新暴露的两条原生 Windows PowerShell 5.1 实操陷阱**：
   - **逐字运行 L25 `node -e '...'` 报错退出 `1`**：PowerShell 5.1 调用原生 `node.exe` 时会剥离单引号内未转义的双引号 `"`，导致 `require("node:fs")` 退化为 `require(node:fs)` 报 `SyntaxError: missing ) after argument list`；在 PS 5.1 改为 `\"` 转义后退出 `0` 并输出准确 SHA512。
   - **PS 5.1 `tar -xOf ... > file` 落盘破坏文件哈希**：`>` 重定向在 PowerShell 5.1 默认写出 UTF-16LE BOM（头部 `fffe2f00`），使 `src/index.ts` 落盘哈希变为 `9c0315aa...` 而与原值失配；需改用 `tar -xf` 直接解包而非 `>` 重定向。
3. **回写与证据边界**：已回写 `experiments/opensrc-ref-integrity/npm-source/README.md`；本项属**外部公开 npm 包实测**，Rust/Cargo 侧 `opensrc` 补丁在原生 Windows 仍未验证，**他仓采用 = 0**。

### 3.26 跨决策页与外部公开仓实测：`context-management.md` L146 → `experiments/click-auto-envvar-error/`（原生 Windows PowerShell 5.1）

为核验第十篇核心决策页 `docs/decisions/context-management.md` L146 链入的 `experiments/click-auto-envvar-error/README.md`（此前仅在 Linux/Python 3.12 实跑，明确标注“其他平台未运行”），2026-12-12 在原生 Windows PowerShell 5.1 清洁环境（清空 `PYTHONUTF8`/`PYTHONIOENCODING`，`uv` CPython `3.12.15` / `pytest 9.0.2`）对真实公开仓 `pallets/click@1077444068ebd88628128f7b4c0803296668ab79` 做改前 vs 改后实测（总耗时 `19.23s`）：

1. **改前真实复现（未打补丁）**：`uv sync --python 3.12 --locked --no-default-groups --group tests` 退出 `0`；执行 Click #3914 探针（`auto_envvar_prefix="MYAPP"`），缺失必填 `--port`（退出 `2`）与非法值 `MYAPP_PORT=notanint`（退出 `2`）均**不含** `MYAPP_PORT`；正常值 `MYAPP_PORT=8080` 退出 `0` 输出 `port=8080`。
2. **改后实跑验收（打上 `change.patch`，SHA256 `c9a3ba54...` 吻合）**：`git apply --check` / `git apply` 均退出 `0`；重跑同一探针，缺失与非法值错误均准确输出 `(env var: 'MYAPP_PORT')` 且正常值保住；执行 `.venv\Scripts\python.exe -m pytest -q`（PowerShell 5.1 须单独设置 `$env:UV_CACHE_DIR` 且将 `.venv/bin/python` 换为 `.venv\Scripts\python.exe`），默认套件 **`2554 passed, 101 skipped, 31000 deselected, 1 xfailed in 5.76s`**（退出 `0`，wall `8.51s`；101 项平台条件跳过与 1 项 xfailed 不计为已验）。
3. **回写与证据边界**：已回写 `experiments/click-auto-envvar-error/README.md` L23 与 `docs/decisions/context-management.md` L146；本项属**外部公开仓实测**（遵循 Pallets 规则未对外提交 PR），macOS / Flask 下游 / hosted CI 仍未验，**他仓采用 = 0**。

### 3.27 跨决策页 `context-management.md` → `experiments/bmad-migration-receipt/` 原生 Windows 复跑（暴露两项真实跨平台失败）

为核验 `docs/decisions/context-management.md` L146 链入的外部公开仓试验 `experiments/bmad-migration-receipt/README.md`（此前仅在 Linux/Python 3.11 实跑，且 L58 宣称“源日志若只需合并到已有可写日志，仍允许只读源”），2026-12-12 在原生 Windows PowerShell 5.1 清洁环境（清空 `PYTHONUTF8`/`PYTHONIOENCODING`，`uv` CPython `3.11.15`）对真实公开仓 `bmad-code-org/BMAD-METHOD@3cf35b6dc97fb8d7e319287a680a9197a8e1036a` 与 `combined.patch`（SHA256 `acc05873730c2cf4788f34427bc512108c5b8b91643ddedc038816e8265f909a`，38,899 B，`git write-tree` `6522a8cfe37a426e97c21643237a3df25bafe6c3`）做改前 vs 改后对照复跑（单次完整流程 `49.46s`–`53.36s`，临时目录事后清零）：

1. **改前基线（未打补丁 `3cf35b6`）**：`uv sync --frozen` 退出 `0`（`5.91s`）；`uv run --frozen python -B -m pytest tools/tests/test_migrate_v6.py -q` 在清洁环境全部通过 **`29 passed in 10.63s`**（退出 `0`）。
2. **改后清洁环境（打上 `combined.patch`，未设 `PYTHONUTF8`）**：`git apply --check` / `git apply --index` 均退出 `0`；重跑 `test_migrate_v6.py` 退出 `1`（**`43 passed, 2 failed in 12.47s`**），暴露两项真实失败：
   - `test_loose_specs_keep_separate_histories_and_same_named_companions` 报 `UnicodeDecodeError: 'gbk' codec can't decode byte 0x94 in position 304`（`pathlib.read_text()` 未显式传 UTF-8）及子进程 reader thread `byte 0x82` 解码失败；
   - `test_a_readonly_source_log_can_merge_into_a_writable_log` 报 `AssertionError: 1 != 0`。
3. **改后补设 `PYTHONUTF8=1` 复跑**：退出 `1`（**`44 passed, 1 failed in 10.95s`**）。编码失败消除，但 `test_a_readonly_source_log_can_merge_into_a_writable_log` 依然失败并暴露明确根因：`error: [WinError 5] 拒绝访问。: '...\\spec-ball\\.memlog.md'`——POSIX 下删除只读文件仅检父目录写权限，而 Windows NTFS 下 `chmod(0o444)` 置 `FILE_ATTRIBUTE_READONLY` 会导致合并后的 `Path.unlink()` 在目标日志和票据已改写后中途失败，直接证伪了 README L58 在 Windows 上的跨平台适用性。
4. **回写与同步修正**：已将两项原生 Windows 边界回写 `experiments/bmad-migration-receipt/README.md` L58/L64 与 `docs/decisions/context-management.md` L146；同步修正 R101 总审指出的 `docs/decisions/product-improvement.md` L57 旧数（`21 项模块测试通过` → `25 项模块测试通过`，与 R96 实测 `test_config_export.py` 25/25 及 `codex-overengineering.md` L82 对齐）。本项属**外部公开仓实测**（未向上游投稿、未在 Windows 复跑完整 `tools/quality.py`），**他仓采用 = 0**。

### 3.28 跨选型入口 `docs/01-agents/README.md` → `experiments/git-filter-repo-config/` 原生 Windows 复跑（CLI 通过与 `core.symlinks=false` 实操边界）

为核验 `docs/01-agents/README.md` L136 链入的公开仓试验 `experiments/git-filter-repo-config/README.md`（此前仅在 Linux 复验，明确标注未验 Windows/macOS），2026-12-12 在原生 Windows PowerShell 5.1 清洁环境（清空 `PYTHONUTF8`/`PYTHONIOENCODING`，隔离 `HOME`/`GIT_CONFIG_GLOBAL`/`GIT_CONFIG_NOSYSTEM=1`，`Git 2.56.0.windows.1` / `Python 3.13.5`）对公开仓 `newren/git-filter-repo@d7b75aca907380f608892cc289e616f195427b99` 与 `candidate.patch`（SHA256 `36bf4afb...`，`git write-tree` `dbad01e37d27c5c1391a0a55b6bb5844f83bd6fe`）做改前 vs 改后实测（总耗时 `38.75s`，临时目录事后清零）：

1. **改前真实复现（未打补丁 `d7b75aca`）**：在临时 Git 仓库追加合法无值配置 `[filter "lfs"]\n\trequired`，直跑 `python git-filter-repo --force --path keep/` 退出 `1`（`0.54s`），在 `git-filter-repo:1713` 精确复现 `ValueError: dictionary update sequence element #8 has length 1; 2 is required`。
2. **改后 CLI、API 与负例实测（`git apply --unidiff-zero`、`git diff --check`、`py_compile` 均退出 `0`）**：同一无值配置仓库直跑 CLI 退出 `0`（`2.06s`），过滤后仅剩 `keep/file.txt`；直调 `GitUtils.get_config_settings` 核实无值/空值返回 `b''`、保留首尾空格 `b'  hi  '`、重复键末项覆盖 `b'second'`、缺失键返回 `None`；三条负例均保住（非仓库退出 `1`、缺 `--path` 退出 `2`、损坏 `.git/config` 退出 `1` 报 `Error: need git >= 2.22.0`）。
3. **暴露原生 Windows 符号链接边界**：在 Git Bash 下执行 `bash t9391-filter-repo-lib-usage.sh -v` 退出 `1`（`27.83s`），报 `NameError: name 'git' is not defined`——根因是上游 `git_filter_repo.py` 为指向 `git-filter-repo` 的 Git 符号链接，Windows 默认 `core.symlinks=false` 检出为纯文本存根 `git-filter-repo`，导致任何 `import git_filter_repo` 失败（须启用符号链接或复制主脚本）。
4. **回写与证据边界**：已回写 `experiments/git-filter-repo-config/README.md` L47 与 `docs/01-agents/README.md` L136；本项属**外部公开仓实测**（Windows `make test` 与 macOS 仍未验，未向上游投稿），**他仓采用 = 0**。

### 3.29 外部 JS/TS 工具实测 `experiments/biome-safe-fix/` 原生 Windows + Node 22 复跑（3×2 消费者矩阵全复现）

为核验 `experiments/biome-safe-fix/README.md`（此前仅在 Linux x86_64 / Node `24.22.1` 运行）在原生 Windows + Node `v22.23.2` 上的可复现性，2026-12-12 在隔离临时目录拉取固定公开仓 `cubing/cubing.js@559907da3f67ac4e516767c475ee7d7612e7ef57` 并安装与 `bun.lock` 同版本的 `@biomejs/biome@2.6.4` 及 5 项运行依赖（冷装 + 复跑 `66.48s`，复核 `protected` 组 `29.64s`，临时目录事后清零），实测 3 组条件 × 2 条真实消费者：

1. **原文件（`source`）**：Node `v22.23.2` 原生 TypeScript 无需额外转译直接运行，原生导入测试 `script/test/src-cubing/import-all.ts` 退出 `0`（`1.59s`），公共 API `randomScrambleForEvent("444")` 退出 `0`（`3.33s`，46 步往返解析一致）。
2. **直接应用 Biome safe-fix（`fixed`，`lint --write --only=complexity/useArrowFunction`，无 `--unsafe`）**：Biome 退出 `0`（`Checked 1 file in 47ms. Fixed 1 file.`），但随后两条真实消费者均退出 `1` 崩溃（`0.51s` / `0.70s`）。
3. **保留单行 suppression 再应用规则（`protected`）**：在 `defineSeed` 匿名构造器前加入 `// biome-ignore lint/complexity/useArrowFunction: https://github.com/biomejs/biome/issues/12372` 后再执行同一 Biome 命令（退出 `0`），两条消费者全部恢复退出 `0`（`import-all.ts` `1.22s`、`randomScrambleForEvent("444")` `2.11s`，45 步）。
4. **回写与证据边界**：已回写 `experiments/biome-safe-fix/README.md` L28/L37；本项属**外部公开仓与官方 npm 包实测**（未验浏览器、完整项目测试或上游 PR #12729 源码构建），**他仓采用 = 0**。

### 3.30 外部公开仓 `experiments/click-help-consumer/`（含 Windows 专属 24 项）与 `experiments/gh-stack-submodule/pin_probe.py` 原生 Windows 复跑

为补齐上述两项此前仅在 Linux 复验的实验边界（`click-help-consumer` 原明确跳过 24 项 Windows 专属测试；`gh-stack-submodule` 仅在 Linux Git 2.47.3/2.52.0 实跑），2026-12-12 在原生 Windows PowerShell 5.1 隔离临时目录完成双向实测（事后临时目录全清零）：

1. **`pallets/click`（`experiments/click-help-consumer/`，总耗时 `22.38s`）**：
   - **上游 PR 漂移核实**：拉取 `refs/pull/3902/head` 返回 `7996a89c5a4ce1c451e2e1c9c5a00eb0c844d4ce`（已非固定候选 `708edcb4844c02d38dba02deab3a78e919abb9f0`），实证了 README L17“先核 SHA、不拿移动分支代替固定提交”规则的必要性，随即按固定 SHA 检出 `BASE`（`6d34602f`）与 `HEAD`（`708edcb4`）。
   - **消费者探针 `probe.py`（`Python 3.13.5`）**：`BASE`（`0.21s`）5/6 断词（仅 `cli-help-65` 通过，`long-word-35`/`65` 最长行 `33`/`64`）；`HEAD`（`0.21s`）6/6 保持完整（最长行 `70`）；两版 `real-command` 均退出 `0`。
   - **原生 Windows 测试套件（`uv sync --locked --no-default-groups --group tests` `1.6s`，`Python 3.14.9`）**：定向套件 `tests/test_formatting.py tests/test_compat.py` **`214 passed in 0.22s`**；完整默认套件 **`2358 passed, 101 skipped, 31000 deselected, 1 xfailed in 5.52s`**（退出 `0`），实跑通过了 Linux 跳过的 24 项 Windows 专属测试（同时跳过 101 项 POSIX 专属测试，非 xfail 总数与 Linux 同为 2459 项）。
2. **纯 Git 子模块 pin 丢失复现 `experiments/gh-stack-submodule/pin_probe.py`（`Python 3.13.5` / `Git 2.56.0.windows.1`，`11.94s`）**：
   - 直跑 `pin_probe.py` 退出 `0`，全部断言通过：`normal` 保留 `S2`（`rebaseExit=0`），`ignore_all` 触发 `skipped previously applied commit` 将 pin 退回 `S1`（`rebaseExit=0`）并保留普通控制文件。
   - **暴露 Windows Git 隔离环境变量边界**：`pin_probe.py` 内的 `GIT_CONFIG_GLOBAL=/dev/null` 在 Git for Windows MSYS2 运行时可正常生效，而改传 Windows 设备名 `GIT_CONFIG_GLOBAL=NUL` 会导致 `git --version` 直接报 `fatal: unable to access 'NUL': Invalid argument`（退出 `128`）。
3. **回写与证据边界**：已回写 `experiments/click-help-consumer/README.md` 与 `experiments/gh-stack-submodule/README.md`；本项属**外部公开仓／纯 Git 机制实测**（`gh-stack` `consumer_probe.py` Linux 二进制、Click hosted CI/macOS/stress 仍标未验），**他仓采用 = 0**。

### 3.31 外部公开仓 `experiments/gitingest-symlink/` 原生 Windows 目录符号链接与 NTFS Junction 复跑

为核验 `experiments/gitingest-symlink/README.md`（此前仅在云端 Linux 实跑，明确标注未验 Windows）在原生 Windows 上的跨平台行为，2026-12-12 在隔离临时目录拉取固定公开仓 `coderamp-labs/gitingest` 的 `BASE`（`4e259a02fe72115bee538271622f1234a81c8e1a`）与 `HEAD`（PR #593 `4859bc41e30833349ab1d3f0decf0003a4c982bc`），使用 `uv` `Python 3.12` 实跑原生相关测试与双链接类型对照（耗时 `17.06s` / `15.99s`，临时目录事后清零）：

1. **原生相关测试（`test_ingestion.py`、`test_pattern_utils.py`、`test_gitignore_feature.py`）**：`BASE` **`13 passed in 0.42s`**、`HEAD` **`14 passed in 0.43s`**（均退出 `0`）。
2. **改前 vs 改后真实目录符号链接与 NTFS Junction 对照**：在同一本地夹具中同时建立 `packages/golang/build.sh`、无关目录符号链接 `packages/other-symlink -> other`（`is_symlink()=True`）及 NTFS 目录联接 `packages/other-junction`（`mklink /J`，`is_dir()=True`、`is_symlink()=False`、`is_junction()=True`），调用公共 `ingest(..., include_patterns={"packages/golang/*"}, include_gitignored=True)`：
   - **`BASE`（`4e259a02`）**：复现混入无关 `SYMLINK: packages/other-symlink -> other`（`has_symlink_in_tree=True`），保留 `build.sh`，不读取 `other/secret.txt` 内容。
   - **`HEAD`（`4859bc41`，`if path.is_dir() and not path.is_symlink():`）**：`other-symlink` 降为 `0`（`has_symlink_in_tree=False`），保留 `build.sh`。
   - **NTFS Junction 边界**：`other-junction` 在 `BASE`/`HEAD` 两版均未出现在输出树中（`has_junction_in_tree=False`），原因是 Python 3.12 中 NTFS junction 的 `is_symlink()` 为 `False`、Gitingest 按普通目录遍历后因无匹配子项将其剪枝，而非走 `SYMLINK:` 分支；另在 Windows 复现 Git 仓库内符号链接需具备 `SeCreateSymbolicLinkPrivilege`（或开发者模式）并启用 `git -c core.symlinks=true`。
3. **回写与证据边界**：已回写 `experiments/gitingest-symlink/README.md` L25；本项属**外部公开仓实测**（完整 10,766 文件 `termux-packages` 的 Windows 检出、WebUI/HTTP 与完整套件仍标未验），**他仓采用 = 0**。

### 3.32 外部公开仓 `experiments/cline-parallel-edits/`（`file-edit-queue.ts`）原生 Windows 大小写、相反顺序与 8.3 短路径实测

为核验 `experiments/cline-parallel-edits/README.md` L32–34（此前仅在 Linux 实测，明确标注未测相反路径顺序、路径别名与 Windows/macOS），2026-12-12 在原生 Windows（`Node v22.23.2`，`win32`，`7.01s`，临时目录清零）稀疏拉取固定候选 `cline/cline@7e2755275539fcdf77eaf1882642cc3d0afe36c4` 的 `sdk/packages/core/src/extensions/tools/executors/file-edit-queue.ts`（28 行），以 Node 22 原生 TypeScript 直接驱动 `serializeFileEdits` 对真实磁盘文件执行 6 组并发读改写矩阵（每组 5 次）：

1. **通过组（4 组全 5/5）**：`same_case`（5/5）、`filename_case_variant`（`pay.js` vs `PAY.JS`，5/5）、`drive_letter_case_variant`（`C:\...` vs `c:\...`，5/5）与双文件相反顺序 `opposite_order_ab_vs_ba`（`[a, b]` vs `[b, a]`，5/5 无死锁），证实候选源码中 `process.platform === "win32" ? filePath.toLowerCase() : filePath` 对大小写变体有效且 Promise 链无交叉死锁。
2. **暴露两项真实 Windows 绕过（2 组均 0/5）**：
   - **`short_vs_long_83_path`（0/5 通过，`lostNet=1` / `lostTax=4`）**：即便两端均经 `path.resolve()` 与 `.toLowerCase()`，Windows 8.3 短路径与 `fs.realpathSync.native` 长路径指向同一物理文件时仍命中不同队列 key，每次并发必丢一项修改。
   - **`backslash_vs_fwdslash_direct`（0/5 通过，`lostNet=3` / `lostTax=2`）**：`serializeFileEdits` 自身不做分隔符归一化，未经调用方 `path.resolve()` 直接混传 `\` 与 `/` 同样绕过队列。
3. **回写与证据边界**：已回写 `experiments/cline-parallel-edits/README.md` L32–34；本项属**外部公开仓核心原语实测**（未在 Windows 复建完整 Cline SDK 或重跑 `editor`/`apply_patch` executor 与 macOS），**他仓采用 = 0**。

### 3.33 外部公开仓 `experiments/drizzle-no-change-upgrade/` 原生 Windows 复跑与 `SYSTEMROOT` 隔离边界修补（2026-12-12，第 110 轮）

- **真实外部对象与读者入口**：同步将第 106–108 轮验证的 Cline 8.3 短路径并发绕过与 Git for Windows `GIT_CONFIG_GLOBAL=/dev/null` vs `NUL`（退出 `128`）两项边界收拢写回核心读者决策页 `docs/decisions/long-tasks.md` L37；并对既有试验 `experiments/drizzle-no-change-upgrade/`（公开仓 `janvorwerk/drizzle-issue-6020@f82ce220` + 公开 npm 包 `drizzle-orm`/`drizzle-kit` `1.0.0-rc.4` 与 `1.0.0-rc.5`，此前仅在 Linux / Node `24.22.1` 跑过）在原生 Windows（`Python 3.13.5` / `Node v22.23.2`）执行真实改前/改后闭环。
- **实测结果与暴露边界**：
  1. **改前直跑暴露两项真实失败**：
     - 浅克隆 `git clone --depth 1` 仅拉取 `d4a741d`（领先基线 `f82ce22` 两提交），导致 `git show f82ce220...:schema.ts` 退出 `128`。
     - 完整克隆后原 `run.py` 仍以退出 `2` 失败（`0.77s`），`test.py` 报 `ERROR: test_real_cli_transitions`（`3.46s`）：`rc4/up.stderr.txt` 暴露原精简 `env` 剥离 `SYSTEMROOT` 令 Windows Node.js `v22.23.2` 在 `node::InitializeOncePerProcess` 直接触发 `Assertion failed: ncrypto::CSPRNG(nullptr, 0)`。
  2. **修补与复跑闭环**：在 `run.py` 提取 `build_isolated_env()`（`win32` 仅透传 `SYSTEMROOT`/`WINDIR`/`COMSPEC` 并将 `USERPROFILE`/`TEMP`/`TMP` 绑定到 `isolated-home`，保持零宿主凭据泄露），并在 `test.py` 补充隔离变量回归后复跑（`43.33s`）：`run.py` 按预期退出 `1`，完整复现 `rc.4`（snapshot v8）与 `rc.5`（snapshot v9）各 `newMigrations=1, statements=4`（`acceptance: {"noChangeUpgradeFailures": 2, "passed": false}`，`cliSha256` 一致）；`test.py -v` 普通（`8.83s`）与 `python -O`（`8.67s`）均 **8/8 OK**。
  3. **回写与证据边界**：已回写 `experiments/drizzle-no-change-upgrade/README.md` 与 `docs/decisions/long-tasks.md` L37；本项属**外部公开仓与 npm 包升级实测**（未连真实数据库、未验无开发者模式/无符号链接权限环境与 macOS），**他仓采用 = 0**。

### 3.34 读者入口收拢（`verification.md` 规则 #8）与 `experiments/aider-git-receipt/` 原生 Windows `cmd_git` 实测（2026-12-12，第 111 轮）

- **真实外部对象与读者入口**：将第 110 轮暴露的 Windows 精简 `env` 剥离 `SYSTEMROOT` 导致 Node.js `v22+` `ncrypto::CSPRNG(nullptr, 0)` 崩溃收拢写回核心读者决策页 `docs/decisions/verification.md`（规则 #8）；同时在原生 Windows（`Python 3.13.5` / `Git 2.56.0.windows.1`）直接拉取 `Aider-AI/aider` 固定基线 `5dc9490bb35f`（`aider/commands.py` SHA-256 `4457e9da5ac3d890...`）与 PR #5846 候选 `fc41b0bd5811`（`2f458b8e0c51c546...`）的 `Commands.cmd_git()`，实跑 11 组真实 Git 双仓矩阵（`25.51s`，临时目录清零）。
- **实测结果与暴露边界**：
  1. **6 组核心矩阵在原生 Windows 1:1 复现**：`A/nested`（基线 `fatal` → 候选仅暂存 A）、`cwd=B` 目标 A（基线误暂存 B → 候选仅暂存 A，B sentinel 保持）、`root=A`（两版仅暂存 A）、绝对 `-C <B>`（无引号反斜杠、引号反斜杠、引号正斜杠两版均仅暂存 B）与 `rev-parse`（基线 B → 候选 A）。
  2. **补齐两项此前未验证边界**：1) 实证**相对 `-C .` 确实改变语义**（`cwd=B` 目标 A 时 `-C . rev-parse --show-toplevel` 基线返回 B、候选返回 A）；2) 验证含空格目录（`repo A`/`repo B`）在 Windows `cmd.exe`（`shell=True`）下的引号与正/反斜杠路径行为一致，同时暴露 `tempfile` 8.3 短路径与 `git rev-parse --show-toplevel` 长路径输出比对须先 `.resolve()`。
  3. **回写与证据边界**：已回写 `experiments/aider-git-receipt/README.md` L52 与 `docs/decisions/verification.md` L30/L40；本项属**外部公开仓核心方法与真实 Git 子进程实测**（未在 Windows 安装完整 `python -m aider` CLI 或重跑全套 pytest，macOS 仍标未验），**他仓采用 = 0**。

### 3.35 外部公开仓 `experiments/svelte-refetch/` 原生 Windows 端到端复跑与三处跨平台修补（2026-12-12，第 112 轮）

- **真实外部对象与读者入口**：复跑 `docs/decisions/verification.md` L98 直接引用的 SvelteKit 翻页案例 `experiments/svelte-refetch/replay-component.sh`（公开仓 `davidbaranek/sveltekit-demo@7dea2077`，Kit `2.48.5` / Svelte `5.43.10` / Runed `0.36.0` / Vite `7.2.2` / `jsdom@26.1.0`，此前仅在 Linux / Node `24.22.3` 复跑），在原生 Windows（Git Bash / Node `v22.23.2`）执行改前/改后闭环。
- **实测结果与暴露边界**：
  1. **改前直跑依次暴露三项真实 Windows 缺陷**：
     - `replay-component.sh` L35 `git worktree add` 未传 `-c core.autocrlf=false`，检出的 `package-lock.json` 被转为 CRLF，在 L36 SHA-256 锁文件校验静默退出 `1`（`16.04s`，零 stderr）。
     - `replay-component.sh` L13 直接将 MSYS2 POSIX 路径 `SVELTE_TEST_TOOLS="$work/tools"` 传给原生 Windows `node.exe`（需 `cygpath -m` 转换）。
     - `server-check.mjs` L10/L25 将 Windows 裸盘符路径传入 ESM 动态 `import(trialDir + '/...')`，在最后阶段 `patched-server` 触发 `ERR_UNSUPPORTED_ESM_URL_SCHEME` 崩溃（前 6 阶段均已通过）。
  2. **修补与复跑闭环**：修补 `replay-component.sh`（`-c core.autocrlf=false` + `cygpath -m`）与 `server-check.mjs`（`pathToFileURL(...).href`）后重跑 `bash experiments/svelte-refetch/replay-component.sh`：**退出 `0`（`69.36s`，临时目录清零）**，完整通过两版生产构建（`base` `6.31s`、`patched` `5.92s`）、`preflight`（exit `0`）、`base-red`（exit `1` 命中 Next 未禁用）、`base-observe`（exit `0`）、`patched-green`（exit `0`）与 `patched-server`（exit `0`，Zod schema/handler 与 SSR 保留初始 pending 标记）。
  3. **回写与证据边界**：已回写 `experiments/svelte-refetch/README.md` L26 与 `docs/decisions/verification.md` L101；本项属**外部公开 SvelteKit 仓组件/服务端编译实测**（未复跑全应用浏览器与 macOS），**他仓采用 = 0**。

### 3.36 外部公开仓 `experiments/pydantic-request-capture/` 原生 Windows 复跑与三处跨平台边界（2026-12-12，第 114 轮）

- **真实外部对象与读者入口**：复跑 `docs/decisions/verification.md` L120 直接引用的 API 录制回放三臂对照 `experiments/pydantic-request-capture/replay.py` 与 `offline_guard.py`（公开仓 `pydantic/pydantic-ai@be329c694aef8be4f55952315611305b06c42c94` 及父提交 `66f10d85fa9d10958b71dc05b908526cae162d70`，此前仅在 Linux 实跑，README L36 明确标明原生 Windows/macOS 未验），在原生 Windows（`Python 3.13.5` 驱动 / `uv 0.11.7` + `CPython 3.12.15` / `pytest 9.1.1` / `vcrpy 8.2.1` / `openai 3.0.0`）执行改前/改后闭环。
- **实测结果与暴露边界**：
  1. **改前直跑依次暴露三项真实 Windows 缺陷**：
     - **uv 工作区依赖组作用域**：按 README 原命令运行 `uv sync --locked --package pydantic-ai-slim --extra openai --group dev --group lint` 在 `uv 0.11.7` 下默认选中 `CPython 3.14.9` 并报 `error: Group 'dev' is not defined in the project's 'dependency-groups' table`（退出 `2`，`17.34s`），因为 `dev`/`lint` 定义在根 `pyproject.toml`；改用根工作区 `uv sync --locked --python 3.12 --group dev --group lint` 后退出 `0`（`21.42s`，`Python 3.12.15`）。
     - **剥离 `SYSTEMROOT` 触发 Python WinSock2 崩溃**：未改 `replay.py` L37 `guard_env` 剥离 `SYSTEMROOT`，首个护栏探针在 `socket.socket()` 初始化阶段直接抛 `OSError: [WinError 10106]`（退出 `1`，`1.22s`），与第 110 轮 Node.js `ncrypto::CSPRNG` 崩溃同源。
     - **全局 monkey-patch `socket.socket.connect` 阻断 Windows `asyncio` 自管道**：修补 `replay.py` 隔离环境后，`offline_guard.py` 护栏探针 2/2 通过，但在 `pytest` setup 阶段 `tests/conftest.py:539` 调用 `asyncio.new_event_loop()` 触发 `BaseProactorEventLoop._make_self_pipe()` → `socket.socketpair()`，而 CPython 在 Windows 上通过回环 `connect()` 模拟 `socketpair()`（Linux 走内核原生系统调用），导致两项测试均在 setup 报 `RuntimeError` 与 `PytestUnraisableExceptionWarning`（退出 `1`，`24.66s`）。
  2. **修补与复跑闭环**：修补 `replay.py`（新增 `build_isolated_env` 在 Windows 透传 `SYSTEMROOT`/`WINDIR`/`COMSPEC`、将 `USERPROFILE`/`TEMP`/`TMP` 指向隔离目录、显式传 `PYTHONUTF8=1` 与 UTF-8 读写）及 `offline_guard.py`（用 `threading.local` 仅在 `socket.socketpair()` 调用期放行原始 `connect`，仍全量拦截一切外部与普通回环 `connect`/`connect_ex`/`getaddrinfo`）后重跑 `replay.py`：**退出 `0`（`60.74s`，临时目录清零 `cleaned=True`）**，完整复现全部三臂结果（`guard_rejection_probes=2`、`fixed_capture` 2P/0F/0E 退出 `0`、`old_capture` 0P/2F/1E 退出 `1` 且命中 `'frequency_penalty': '<stripped>'` 与 `[None, None, None, None]`、`old_recording` 2P/0F/0E 假绿退出 `0`）。
  3. **回写与证据边界**：已将第 112 轮 Node ESM `pathToFileURL` 边界回写 `docs/decisions/verification.md` 规则 #2，将本轮 Python WinSock2 `[WinError 10106]` 与 Windows `asyncio` `socket.socketpair()` 离线护栏边界回写 `docs/decisions/verification.md` 规则 #8，并更新 `experiments/pydantic-request-capture/README.md` L36；本项属**外部公开仓两项原生测试与三臂离线对照实测**（未跑 Pydantic AI 全套、hosted CI、其他 provider、真实 Cerebras 服务与 macOS），**他仓采用 = 0**。

### 3.37 跨指南页 `docs/16-building-agents.md` → `experiments/agent-framework-call-id/` 原生 Windows 二次边界验证（2026-12-12，第 115 轮）

- **真实外部对象与读者入口**：复跑 `docs/16-building-agents.md` L169–173 与 `docs/13-frontier-radar.md` L95 直接引用的 Microsoft Agent Framework 案例 `experiments/agent-framework-call-id/consumer_probe.py`（公开 PyPI 包 `agent-framework-core==1.24.0` 与 `1.22.0`，对应上游 Issue `#9454`，此前仅在 Linux CPython `3.12.14` 复跑），用于独立验证第 111/114 轮写入 `docs/decisions/verification.md` 规则 #8 的跨模块复用效果。
- **实测结果（改前原指引 vs 改后规则 #8 隔离环境）**：
  1. **改前直跑失败**：按原 README L62 使用精简 `env -i HOME=... PATH=...`（剥离 `SYSTEMROOT`）在原生 Windows `CPython 3.12.15` 运行 `consumer_probe.py`，在文件第 7 行 `import asyncio` → `windows_events.py` → `import _overlapped` 阶段即抛 `OSError: [WinError 10106]` 崩溃（退出 `1`，`0.21s`），且原指引 `venv/bin/python` 在 Windows 不存在（应为 `venv/Scripts/python.exe`）。
  2. **改后规则 #8 复跑通过**：保留 `SYSTEMROOT`/`WINDIR`/`COMSPEC`、将 `USERPROFILE`/`TEMP`/`TMP` 指向隔离目录并设 `PYTHONUTF8=1` 后，**双正式版全部退出 `0`**：
     - `agent-framework-core==1.24.0`（锁定 `requirements.txt`，`uv venv` `0.32s` + `uv pip install` `0.50s`）：`consumer_probe.py` 耗时 **`1.17s`**，`all_assertions="passed"`，6 组流式/非流式逆序并发配对 + 2 组守卫派发 + 1 组空 provider ID 回填反例（`fallback_warnings=2`）+ 4 项无效 ID 拦截全通过，`cleaned=True`。
     - `agent-framework-core==1.22.0`（`uv venv` `0.36s` + `uv pip install` `0.99s`）：`consumer_probe.py` 耗时 **`1.30s`**，`all_assertions="passed"`，同样 9 场景 + 4 项拦截全通过，`cleaned=True`。
  3. **回写与证据边界**：已回写 `experiments/agent-framework-call-id/README.md` L68 与 `docs/16-building-agents.md` L173；本项属**外部公开 SDK 正式包两版本原生 Windows 实测**（未在 Windows 另跑上游固定主干 checkout，未测真实模型/HTTP 代理/上游完整套件与 macOS），**他仓采用 = 0**。

### 3.38 跨决策页 `experiments/ruff-import-consumer/` 与 `experiments/skills-linked-parent/` 原生 Windows 复跑与平台差异边界（2026-12-12，第 116 轮）

- **真实外部对象与读者入口**：同步复跑 `docs/decisions/verification.md` L192 引用的 `experiments/ruff-import-consumer/replay.py`（PyPI `ruff==0.17.3` + `openai==3.46.0` + `pydantic==2.14.3`）与 `docs/decisions/skills-and-plugins.md` 引用的 `experiments/skills-linked-parent/consumer_probe.py`（npm `skills@1.7.4` + 官方 `find-skills/SKILL.md`）。
- **实测结果与暴露边界**：
  1. **`ruff-import-consumer` 暴露 `Path.write_text` 省略 `newline='\n'` 的哈希漂移**：原生 Windows `CPython 3.12.15` 直跑未改 `replay.py` 退出 `0`（`10.01s`），三组消费与 F401/F821 极性全部一致，但 `Path.write_text(text, encoding='utf-8')` 在 Windows 默认转 CRLF，导致三组 `after_sha256` 全部偏离 Linux `results.json`（如 `untouched` 从 `12d317797326` 漂移为 `3f99b74aa1ad`）；补入 `newline='\n'` 与子进程显式 UTF-8 解码后重跑退出 `0`（`11.56s`，`cleaned=True`），三组 `after_sha256`（`12d317797326` / `3aaf64a16145` / `91f51b889fa9`）与 Linux **3/3 逐字节一致**。
  2. **`skills-linked-parent` 再次印证规则 #8 并界定 POSIX-only 缺陷边界**：未改 `consumer_probe.py` 在原生 Windows Node `v22.23.2` 因剥离 `SYSTEMROOT` 于 `ordinary/install` 触发 `Assertion failed: ncrypto::CSPRNG(nullptr, 0)`（退出 `2`，`0.24s`）；修补 `SYSTEMROOT`/`USERPROFILE`/`TEMP`/`TMP` 与 UTF-8 后，`ordinary/install` 通过（`mode=symlink`、`readable=True`、`use` 退出 `0`），而 `dotfiles/install` 在 Windows 下保持可读未出现 Linux 的相对符号链接悬空（退出 `2`，`1.14s`，`cleaned=True`），证实 `skills #481` 属 POSIX 相对符号链接缺陷，不外推为 Windows 同表现。
  3. **回写与证据边界**：已将 `newline="\n"` 约束并入 `docs/decisions/verification.md` 规则 #4，并更新两处实验 `README.md`；本项属**外部公开包原生 Windows 实测**（未跑上游全套测试、macOS 或真实服务），**他仓采用 = 0**。

### 3.39 跨指南页 `docs/15-task-playbooks.md` 与 `docs/08-multi-agent.md` 原生 Windows 双实测：`vitest-worker-env` 与 `python-import-provenance`（Round #118）

- **任务入口**：
  1. `docs/15-task-playbooks.md` L455 → `experiments/vitest-worker-env/consumer_probe.py`（官方 npm 包 `vitest@4.1.11` 与 `vitest@5.0.5` + `vite@8.3.5`，原生 Windows Node `v22.23.2` / npm `10.9.8` / Python `3.13.5`）。
  2. `docs/08-multi-agent.md` L449 → `experiments/python-import-provenance/test_provenance.py`（原生 Windows CPython `3.13.5` 常规与 `python -O`）。
- **改前失败路径与改后实证**：
  1. **`vitest-worker-env` 暴露 npm 10.9.8 peer 解析故障与第 4 次规则 #8 复现**：按原 README `npm --prefix ... --userconfig ...` 在仓根报 `ENOENT`（`package.json` 缺失），切入安装目录后默认 peer 解析在 `vitest@4.1.11`+`vite@8.3.5` 触发 Arborist `#loadPeerSet` `Cannot read properties of null (reading 'edgesOut')`（退出 `1`，`33.74s`）；改用目录内 `NPM_CONFIG_USERCONFIG`/`NPM_CONFIG_GLOBALCONFIG` + `--legacy-peer-deps` 后两版干净装完（`22.69s`）。随后未改 `consumer_probe.py` 在版本探针即因 `clean_env()` 剥离 `SYSTEMROOT` 触发 Node `v22.23.2` 退出码 `134`（`0.25s`）。修补 `clean_env()` 保留 Windows 最小运行键并显式 UTF-8 解码后，7 组对照全量通过（退出 `0`，`6.19s`，`cleaned=True`），通过/失败数与实际 worker 数均与 Linux 原表一致；同时实测已存在 `--root` 与缺安装两项负例均退出 `2`。
  2. **`python-import-provenance` 原生 Windows 零改动双模式全绿**：`test_provenance.py`（已用 `Scripts/python.exe` + `resolve()`）在原生 Windows CPython `3.13.5` 下常规（`5.8s`）与 `python -O`（`9.66s`）均 `4/4 OK`（含 `WRONG_ARTIFACT` 与 `WRONG_NAMESPACE_OWNER` 两条预期拒绝）。
  3. **回写与证据边界**：已回写 `experiments/vitest-worker-env/README.md`、`docs/15-task-playbooks.md` L455、`experiments/python-import-provenance/README.md` 与 `docs/08-multi-agent.md` L449；前者属**外部公开包原生 Windows 实测**，后者属**离线合成机制试验**（未跑上游完整套件、原数据库项目、构建后端/native extension 或 macOS），**他仓采用 = 0**。

### 3.40 跨指南页 `docs/09-review-and-quality.md` 与 `zod-patch-defaults` 原生 Windows 双实测：`uv-lock-revision` 与 `zod@4.6.7`（Round #119）

- **任务入口**：
  1. `docs/09-review-and-quality.md` L262 → `experiments/uv-lock-revision/reproduce.py`（公开仓 `github/spec-kit@ec9a6f3b94c0aa856f77e550785a1ddde1993de1` + 官方 Windows x86_64 MSVC `uv 0.12.10` / `0.13.7` + CPython `3.12`）。
  2. `experiments/zod-patch-defaults/replay.mjs`（官方 `zod@4.6.7`，原生 Windows Node `v22.23.2` / npm `10.9.8`）。
- **改前失败路径与改后实证**：
  1. **`uv-lock-revision` 暴露规则 #4 编码缺陷与 POSIX 路径硬编码**：未改 `reproduce.py` 在真实 Spec Kit 仓上通过前 7 步后，在 L120 因 `manifest.read_text()` 缺 `encoding="utf-8"` 触发 `UnicodeDecodeError: 'gbk' codec can't decode byte 0x94`（退出 `1`，`7.92s`），且 L152 硬编码 `bin/specify`；修补子进程/文件 UTF-8 读写及 `Scripts/specify.exe` 分支后，在线（`11.14s`）与 `--offline`（`10.13s`）均退出 `0` 跑通全部 13 步（含真实 `specify init` 生成 `.specify/templates/spec-template.md` 与 `.agents/skills/*/SKILL.md`，`cleaned=True`），三组锁文件 SHA-256（`b92515b2f3f7` / `2b9da50f9844` / `b92515b2f3f7`，52 包身份不变）与 Linux `results.json` 逐字节一致；已存在 `--work` 负例退出 `1`。
  2. **`zod-patch-defaults` 原生 Windows 零改逐字节一致**：复制至临时目录运行 `npm ci --ignore-scripts --no-audit --no-fund`（`1.96s`）与 `node replay.mjs`（`0.20s`）均退出 `0`（`cleaned=True`），JSON 输出与 `result.json` 逐字节一致。
  3. **回写与证据边界**：已回写 `experiments/uv-lock-revision/{reproduce.py,README.md}`、`docs/09-review-and-quality.md` L264 与 `experiments/zod-patch-defaults/README.md`；两项均属**外部公开仓／公开包原生 Windows 实测**（未跑 Docker、完整上游测试、真实框架端点、TS 类型检查、macOS 或模型），**他仓采用 = 0**。

### 3.41 跨决策页 `docs/decisions/verification.md` 规则 #4 边界深化：`typer-metavar-consumer` 与 `pydantic-config-consumer` 原生 Windows 双实测（Round #120）

- **任务入口**：
  1. `experiments/typer-metavar-consumer/replay.py`（公开仓 `fastapi/typer` 5 个固定提交构建 5 个隔离 worktree，`uv sync` `12.74s`，CPython `3.12.15` / `Rich 15.0.0`）。
  2. `experiments/pydantic-config-consumer/replay.py`（官方 `pydantic==2.14.3` + `pydantic-core==2.50.4`，CPython `3.12.15`）。
- **改前失败路径与改后实证**：
  1. **`typer-metavar-consumer` 暴露“单侧 `PYTHONIOENCODING` 管道解码崩溃”新边界**：未改 `replay.py` 在原生 Windows 首次执行即于 L49 崩溃（退出 `1`，`2.74s`），根因是脚本给子进程设置了 `PYTHONIOENCODING='utf-8'`（Rich 报错输出 UTF-8 框线字符），但父进程 `subprocess.run(..., text=True)` 漏传 `encoding='utf-8'`，致使 Windows `subprocess._readerthread` 按 `gbk` 解码报 `UnicodeDecodeError: 'gbk' codec can't decode byte 0x80 in position 71`，`p.stderr` 退化为 `None` 并触发 `TypeError: argument of type 'NoneType' is not iterable`。修补三处 `subprocess.run`（补 `encoding='utf-8', errors='replace'`）、显式 UTF-8 写 `app.py` 并保留 Windows 最小环境键后，全部 15 臂（60 次 CLI 调用）退出 `0`（`20.34s`，`CASES_MATCH=True`，缺参负例退出 `2`，临时 worktree 清理干净）。
  2. **`pydantic-config-consumer` 原生 Windows 零改逐项一致**：隔离安装 `pydantic==2.14.3`/`pydantic-core==2.50.4`（`0.74s`）后直接执行 `replay.py` 退出 `0`（`0.53s`，`cleaned=True`），22 项矩阵与 16 项正常/报错对照全部通过且与 Linux `results.json` 逐项一致。
  3. **回写与证据边界**：已将“子进程 `PYTHONIOENCODING='utf-8'` 须与父进程 `subprocess.run(..., encoding='utf-8', errors='replace')` 成对出现”回写 `docs/decisions/verification.md` 规则 #4，并更新两处实验 `README.md`；两项均属**外部公开仓／公开包原生 Windows 实测**（未跑 macOS、Python 3.14.5、完整上游套件、shell completion 或递归泛型），**他仓采用 = 0**。

---

## 4. 回写到读者入口的 8 条跨 OS 验证规则

已直接回写 [docs/decisions/verification.md](../decisions/verification.md) 正文（不新造检查器）：
1. **非法字符前置校验**：不假设 `Path.resolve()` 在各 OS 对 `\x00` 等非法路径抛同一种异常。
2. **跨平台路径契约统一 `.as_posix()`（Node ESM 动态导入用 `pathToFileURL`）**：JSON 诊断、清单输出及测试相对路径断言统一 POSIX 分隔符；Node.js ESM 动态 `import()` 遇到原生 Windows 盘符路径必须改用 `pathToFileURL(p).href`，避免 `ERR_UNSUPPORTED_ESM_URL_SCHEME`。
3. **路径 containment 与安全拦截两端统一 `.resolve()`**：避免 Windows 8.3 短路径与长路径失配引发误报或安全断言漏报。
4. **文本夹具读写显式传 `encoding="utf-8"`（写 LF 夹具加 `newline="\n"`）**：避免 Windows 非 UTF-8 区域默认走 `gbk`/`cp1252` 导致 UTF-8 夹具报 `UnicodeDecodeError`，以及 `Path.write_text()` 默认转 CRLF 引发 SHA-256 哈希漂移。
5. **SQLite 连接显式关闭（`contextlib.closing` + `with db:`）**：避免 `with sqlite3.connect(...)` 只提交不关句柄在 Windows 触发 `PermissionError: [WinError 32]`。
6. **先区分“被测实现缺 OS 原语”还是“夹具耦合工作树”**：Git 对象或暂存区索引类被测实现直接用 `git hash-object` + `git mktree -z` 构夹具（写树/提交用 `git commit-tree` / `git update-index --chmod=+x`，写隔离暂存区索引改用单命令 `git -c core.protectNTFS=false read-tree`，避免 `update-index -z --index-info` 静默丢行）做到 0 跳过；仅当被测实现自身依赖目标 OS 不存在的原语（如 `os.mkfifo`/`os.killpg`/`os.getpgrp`）时，单独拆出并用 `skipUnless` 显式标未验，纯 mock 单测补 `create=True` 照常实跑。
7. **先核 Git `core.autocrlf` 与 `.gitattributes` 换行符契约**：遇到大面积 `'\n' != '\r\n'` 模板/快照失败时，先排查 Windows Git `core.autocrlf=true` 检出转换，再判断是否真为实现缺陷。
8. **Windows 隔离环境变量白名单须保留 `SYSTEMROOT`（及按需 `WINDIR`/`COMSPEC`），离线 socket 护栏须放行 `socketpair()`**：精简 `env` 剥离 `SYSTEMROOT` 会令 Windows Node.js `v22+` 触发 `Assertion failed: ncrypto::CSPRNG(nullptr, 0)`（退出 `2`）并令 Python WinSock2 `socket.socket()` 报 `OSError: [WinError 10106]`，同时须将 `USERPROFILE`/`TEMP`/`TMP` 重定向到隔离目录；monkey-patch `socket.socket.connect` 做离线护栏时须对 `socket.socketpair()` 做线程局部放行以免阻断 Windows `asyncio` 自管道。

---

## 5. 验收与未验证边界

- **本仓样板自测（2026-12-12，原生 Windows，Python 3.13.5）**：
  - `tests/test_check_repo.py` + `tests/test_template_portability.py`（普通 + `python -O`）：22/22 通过。
  - `tests/test_validate_relay.py`（普通 + `python -O`）：18 通过 + 1 跳过（`os.mkfifo`），0 失败。
  - `tests/test_prepare_git_delivery.py`（普通 + `python -O`）：16/16 通过（0 跳过）。
  - `tests/test_check_public.py`（普通全量 + `python -O` 定向）：56/56 通过（0 跳过）。
  - `tests/test_check_offline.py`（普通 + `python -O`）：22 通过 + 2 跳过（POSIX 进程组/FIFO），0 失败。
  - `experiments/context-results-audit/test_p48_selection_replay.py`（普通 + `python -O`）：26/26 通过（0 跳过）。
  - `experiments/recovery-outcome/outcome_probe.py`（普通 + `python -O`）：21/21 通过（0 跳过）。
  - 补充核验：`tests/test_protect_paths.py` + `tests/test_protect_drive_case.py` 共 **42/42 通过**；`tests/test_config_export.py`（修补 `/bin/bash` 硬编码与子进程 UTF-8 读取后，普通与 `-O` 清洁环境）**25/25 通过**；`test_validate_task.py`、`test_execution_snapshot.py`、`test_hook_test_support.py`（13 项 1 跳过）清洁环境均退出 `0`（`test_template_overlay.py` 4 项 `unity`/`unreal` 失败属游戏模板域未越界改动；`test_absorption_batch.py` 72 项因 `frozen_git_object_unavailable` 失败）；`experiments/workflow-ablation/evaluator` **10/10 通过**；`scripts/check_repo.py`（1175 文件 0 错误）；`scripts/check_public.py`（1803 文件 0 发现）；`git diff --check` 0 错误。
- **外部公开仓库／npm 包边界实测**：
  - `bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（原生 Windows Python 3.13.5）：默认 `core.autocrlf=true` 基线 6/363 FAIL → `core.autocrlf=false` 重检出后零改代码 **363/363 OK（0.293s）**。
  - `Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（原生 Windows Python 3.13.5）：裸源码直跑 430/1,253 ERROR（缺 `entry-points` 元数据）→ 隔离 `.venv` 中 `pip install -e .` + `pyyaml` 后，在 `core.autocrlf=true` 下仍 **1,253 项 0 FAIL / 0 ERROR（52 skip，3.807s）**，验证了规则 #7 的“何时不必重检出”边界。
  - **非 Python 入口 npm tarball 实测**（原生 Windows PowerShell 5.1 / Node `v22.23.2` / npm `10.9.8`）：`nanoid@5.1.5` 与 `@jridgewell/sourcemap-codec@1.5.0` 在含空格隔离目录的打包、安装与 ESM/CJS/CLI 全部退出 `0`；`jridgewell/sourcemap-codec@363fb9b` 源码直打与 `prepack` stdout 探针暴露 4 项实操边界（`--pack-destination` 缺目录报 `ENOENT`、未构建时 `pack`/`install` 双静默退出 `0` 但 `import` 报 `ERR_MODULE_NOT_FOUND`、`prepack` stdout 即使加 `--silent` 也破坏 `--json`、Node 22 `require(esm)` 掩盖旧版 CJS 契约），均已回写 `docs/decisions/verification.md`。
  - **非 Python 入口 `tsc --tsBuildInfoFile` 实测**（原生 Windows PowerShell 5.1 / TS `4.5.4` 与 `5.8.3`）：证实原“无损命令”在 `incremental+outDir` 下未加 `--noEmit` 会直接覆写 `dist/`，`jridgewell/sourcemap-codec@363fb9b`（TS `4.5.4`）无 `incremental` 直接报 `TS5069`（退出 `2`），隔离目录未设 `"types": []` 会向上穿透祖先 `node_modules/@types` 报 5 条无关 `TS2792`，均已回写 `docs/decisions/verification.md`。
  - **跨决策页 `long-tasks.md` Git worktree 实测**（原生 Windows Git `2.56.0.windows.1`）：证实浅克隆未拉取 SHA 使 `merge-base --is-ancestor` 返回 `128`（非仅 `1`）、同分支 `worktree add` 返回 `128`、子 worktree 写 `git config core.autocrlf false` 污染共享 `.git/config` 并令干净 worktree 阻断 `worktree remove`（退出 `128`），需先启用 `extensions.worktreeConfig true` 再用 `--worktree`，已回写 `docs/decisions/long-tasks.md`。
  - **既有试验 `experiments/release-title-roundtrip/` 原生 Windows 复跑**（PowerShell 5.1 / Node `v22.23.2` / npm `10.9.8` / Git `2.56.0`）：克隆 `googleapis/release-please-action@v5.0.0`（`45996ed1`）并装 `release-please@17.6.0` / `17.11.2`，`test.cjs` 4/4 通过（433.7ms），`run.cjs` 预期退出 `1`（6 项 1 失败，5,094 字符逐字一致，`core.autocrlf=true` 下标题段未转 CRLF），已将 Node 22+ 与 PowerShell 5.1 复跑命令回写其 `README.md`。
  - **跨决策页 `planning-and-tests.md` → `experiments/replay_oil_ui_css.py` 原生 Windows 复跑与修补**（Python 3.13.5 / Node `v22.23.2`）：原样直跑 `oil-oil/oil-ui@7002e1a3` 在 L72 因未向子进程传 `PYTHONUTF8=1` 触发 `UnicodeDecodeError (0xd5)` → `TypeError (NoneType)` 崩溃（退出 `1`）；补齐子进程 UTF-8 环境变量与原生 Windows 路径测试启用后退出 `0`（**59/59** 非浏览器测试通过 + 5 项 CLI 验收通过，仅 3 项浏览器测试未运行），已补 `tests/test_replay_oil_ui_css.py` 并回写 `docs/decisions/planning-and-tests.md`。
  - **跨决策页 `migrations.md` ESLint 9→10 原生 Windows 复跑**（PowerShell 5.1 / Node `v22.23.2` / `eslint@9.39.4` & `10.0.0`）：复现全部跨目录查找与双绝对路径切换矩阵，并暴露 `--print-config` 参数顺序（`--config` 放其后报 `path::String required` 退出 `2`）与配置 `files` glob 写反斜杠 `subdir\\*.js` 在 Windows 根目录静默失配（`warn`／退出 `0`）两项实操边界，已回写 `docs/decisions/migrations.md`。
  - **跨决策页 `instruction-files.md` 与 `experiments/instruction-file-lint/` 原生 Windows 复跑**（PowerShell 5.1 / CPython 3.13.5 / `uv 0.11.7` CPython 3.14.9）：`check_harness_and_loading.py` 普通与 `-O` 均 `9/9` 通过；外部 `openintelligence-labs/agents-md-lint@9f852cf` 改前 48/48 通过（`CLAUDE.md` 20/4 退出 `1`、缺输入退出 `0`），打上 `change.patch` 后 60/60 通过 + `ruff check`/`format` 全过（`CLAUDE.md` 17/1 退出 `1`、缺输入退出 `2`），并实证非 UTF-8 PowerShell 纯文本 stdout 乱码须用 `--json` 或 `PYTHONUTF8=1`，已回写 `experiments/instruction-file-lint/README.md`（macOS 与远端 CI 仍未验）。
  - **跨决策页 `migrations.md` `cattrs` 三 wheel 脚本原生 Windows Git Bash 复跑与修补**（Git Bash / CPython 3.12.15 / `uv 0.11.7`）：原样直跑 `replay_posix.sh` 在 L34 报 `UnicodeDecodeError (gbk 0x93)` 退出 `1`，继而暴露 L62 `command -v` 缺 `.exe`（退出 `2`）、`\r` 残留与 `bin/python` 硬编码；修补 4 处跨平台缺陷后在清洁环境 32.63s 端到端退出 `0` 复现全部 6 组矩阵（`base` 22F/2P & 11P、`candidate` 24P & 6F/5P、`integrated` 24P & 11P），已回写 `replay_posix.sh` 与 `docs/decisions/migrations.md` L104。
  - **跨决策页 `skills-and-plugins.md` TanStack Router 传递依赖 Skill 读取实测**（原生 Windows Node `v22.23.2` / `npm 10.9.8` / `pnpm 11.21.0`）：真实安装 `@tanstack/react-router@1.171.0` → `@tanstack/router-core@1.172.0`，证实 pnpm 无顶层提升（`pnpm list` 默认隐藏而 `--depth Infinity` 显示）与 npm 均退出 `0` 读出 `SKILL.md`（9,210 B）、空目录退出 `2`，并暴露 PowerShell 5.1 管道传中文脚本进 `node` stdin 的 CP936 变 `?` 边界，已回写 `docs/decisions/skills-and-plugins.md` L144。
  - **跨决策页 `permissions-and-hooks.md` 路径 Hook 与 `agent-budget-circuit-breaker` 原生 Windows 清洁环境实测**（CPython 3.13.5 / Git Bash，清空 `PYTHONUTF8`/`PYTHONIOENCODING`）：`protect-paths.sh` 合成回归 42/42 通过，但直跑清洁环境暴露两项被测试夹具掩盖的真实边界（无 `jq` 时未转义 UTF-8 中文路径因 CP936 退出 `1` 故障放行；Git Bash `/c/...` 与 `C:\...` 混用静默退出 `0` 放行），已回写 `docs/decisions/permissions-and-hooks.md` L151；`check_agent_budget_circuit_breaker.py` `--selftest`（普通/`-O` 20/20）、16 条真实公开 SWE-bench 轨迹 `replay-public` 与 `demo-synthetic` 全退出 `0`，已回写其 `README.md`；`experiments/pnpm-skill-distribution/` 因本机 `pnpm 11.21.0 < 12.11.0` 维持 Windows 未验证标注。
  - **跨决策页 `upstream-contributions.md` 无损预检与 `git merge-tree` 实测**（原生 Windows Git `2.56.0.windows.1` / PowerShell 5.1）：在公开仓 `openintelligence-labs/agents-md-lint@9f852cf`（真实 `change.patch` 冲突）与中文/CRLF 夹具上复验 `git diff --check` 与 `git merge-tree` 零工作树污染，暴露三项原生 Windows 边界（非 ASCII 冲突路径默认八进制转义须加 `-c core.quotepath=false`/`-z`；`--stdin` 容忍 CRLF 但在 PowerShell 5.1 须按 `[char]0` 切分；`git diff --check` 退出 `2` 可拦截误交 CRLF），已回写 `docs/decisions/upstream-contributions.md` L68。
  - **外部公开仓 `experiments/testmon-outer-coverage/` 原生 Windows 复跑**（PowerShell 5.1 / `uv` CPython `3.11.15` / `pytest==8.3.5` / `coverage==7.8.2` / `pytest-cov==6.2.1` / `pytest-xdist==3.8.0`）：实测原指引 `py -3.11` 在未注册 Launcher 环境下退出 `103`，改用 `uv venv --python 3.11 --seed ../venv` 后 `git apply --index` 索引树仍为 `468804f7017eda3415bf425907372796de90cc19`，30 项定向回归 **30 passed in 22.08s（退出 `0`）**，已回写 `experiments/testmon-outer-coverage/README.md` L34 与 `docs/decisions/codex-overengineering.md` L22（原生 Windows 完整套件与 3.14/3.15 仍标未验）。
  - **外部公开包 `experiments/opensrc-ref-integrity/npm-source/` 原生 Windows 复跑**（PowerShell 5.1 / Node `v22.23.2` / npm `10.9.8` / GNU tar `1.35`，8.85s）：实测 `next-auth@5.0.0-beta.31` 在线/热缓存/冷缓存/ETARGET/ENOENT 全矩阵（53,378 字节与 SHA512/SHA256 逐字节吻合），并暴露 PS 5.1 逐字跑 `node -e '...'` 因剥离 `"` 退出 `1`（须 `\"` 转义）及 `tar -xOf ... > file` 写成 UTF-16LE BOM 破坏哈希（须改 `tar -xf`）两条边界，已回写 `experiments/opensrc-ref-integrity/npm-source/README.md`（Rust/Cargo 侧 `opensrc` 补丁在无 Cargo 环境保持未验）。
  - **跨决策页 `context-management.md` → `experiments/click-auto-envvar-error/` 原生 Windows 复跑**（PowerShell 5.1 / `uv` CPython `3.12.15` / `pytest 9.0.2`，19.23s）：在公开仓 `pallets/click@1077444` 复现 Click #3914 改前漏 `MYAPP_PORT` 与改后补齐 `(env var: 'MYAPP_PORT')`，默认测试套件 **`2554 passed, 101 skipped, 31000 deselected, 1 xfailed in 5.76s`**（退出 `0`，条件跳过与 xfailed 不计为已验），已回写 `experiments/click-auto-envvar-error/README.md` L23 与 `docs/decisions/context-management.md` L146。
  - **跨决策页 `context-management.md` → `experiments/bmad-migration-receipt/` 原生 Windows 复跑**（PowerShell 5.1 / `uv` CPython `3.11.15`，49.46s）：在公开仓 `bmad-code-org/BMAD-METHOD@3cf35b6` 验证基线 `29/29` 通过（10.63s），候选 `combined.patch`（`git write-tree` `6522a8c...`）在清洁 CP936 环境 `43 passed, 2 failed`（12.47s），补设 `PYTHONUTF8=1` 后 `44 passed, 1 failed`（10.95s），暴露无 `PYTHONUTF8=1` 时 `gbk` 解码失败与 NTFS 只读源 `.memlog.md` 合并后 `unlink()` 报 `[WinError 5]` 两项真实跨平台失败，已回写 `experiments/bmad-migration-receipt/README.md` L58/L64 与 `docs/decisions/context-management.md` L146，并同步修正 `docs/decisions/product-improvement.md` L57 旧数（21→25 项）。
  - **跨选型入口 `docs/01-agents/README.md` → `experiments/git-filter-repo-config/` 原生 Windows 复跑**（PowerShell 5.1 / `Git 2.56.0` / `Python 3.13.5`，38.75s）：在公开仓 `newren/git-filter-repo@d7b75aca` 复现 #739 改前 `ValueError`（退出 `1`）与改后 CLI/API/三条负例通过（退出 `0`，`2.06s`），并暴露 Windows 默认 `core.symlinks=false` 令 `git_filter_repo.py` 检出为纯文本存根导致 `t9391` 与 `import git_filter_repo` 报 `NameError` 的真实边界，已回写 `experiments/git-filter-repo-config/README.md` L47 与 `docs/01-agents/README.md` L136。
  - **外部 JS/TS 工具 `experiments/biome-safe-fix/` 原生 Windows + Node `v22.23.2` 复跑**（`@biomejs/biome@2.6.4` + `cubing/cubing.js@559907da`，66.48s / 29.64s）：复现全部 3×2 消费者矩阵（原文件 `import-all.ts` 与 `randomScrambleForEvent("444")` 均退出 `0`；直接跑 `useArrowFunction` Biome 退出 `0` 但两消费者均退出 `1`；加单行 suppression 后 Biome 与两消费者恢复退出 `0`），已回写 `experiments/biome-safe-fix/README.md` L28/L37。
  - **外部公开仓 `experiments/click-help-consumer/` 与 `experiments/gh-stack-submodule/pin_probe.py` 原生 Windows 复跑**（`Python 3.13.5` / `uv` `Python 3.14.9` / `Git 2.56.0.windows.1`）：`pallets/click` 核实 `refs/pull/3902/head` 已漂移至 `7996a89c`，按固定 SHA 复现 `probe.py`（`BASE` 5/6 断词 → `HEAD` 6/6 完整，各 `0.21s`）与完整默认套件 **`2358 passed, 101 skipped, 31000 deselected, 1 xfailed in 5.52s`**（补齐 Linux 跳过的 24 项 Windows 专属测试）；`pin_probe.py` 退出 `0`（`11.94s`）复现 `ignore=all` 退回 `S1` 并暴露 `GIT_CONFIG_GLOBAL=NUL` 报 `Invalid argument`（退出 `128`）边界，已回写两处 `README.md`（`consumer_probe.py` Linux 二进制与 macOS 仍标未验）。
  - **外部公开仓 `experiments/gitingest-symlink/` 原生 Windows 复跑**（`coderamp-labs/gitingest` `4e259a02` vs PR #593 `4859bc41`，`uv` `Python 3.12`，`17.06s` / `15.99s`）：原生相关测试 `BASE` 13 passed（`0.42s`）、`HEAD` 14 passed（`0.43s`）；公共 `ingest` 在含真实目录符号链接与 NTFS junction（`mklink /J`）的本地夹具上复现 `BASE` 混入 `SYMLINK: packages/other-symlink -> other` → `HEAD` 降为 `0`，并核实 NTFS junction（`is_symlink()=False` / `is_junction()=True`）按普通目录遍历后无匹配子项被剪枝及 Windows `core.symlinks=true` 检出边界，已回写 `experiments/gitingest-symlink/README.md`（完整 `termux-packages` Windows 检出与 WebUI/HTTP 仍标未验）。
  - **外部公开仓 `experiments/cline-parallel-edits/` 原生 Windows 队列原语实测**（`cline/cline@7e27552` `file-edit-queue.ts`，`Node v22.23.2`，`7.01s`）：验证同路径、文件名大小写、盘符大小写及双文件相反顺序 `[a, b]` vs `[b, a]` 均 **5/5 通过**；同时实证暴露 Windows 8.3 短路径 vs `fs.realpathSync.native` 长路径（经 `path.resolve()` 仍 **0/5**，丢 `net` 1 次 / 丢 `tax` 4 次）与直传 `\`/`/`（**0/5**，丢 `net` 3 次 / 丢 `tax` 2 次）两项真实绕过，已回写 `experiments/cline-parallel-edits/README.md`（Windows 完整 SDK 构建/executor 与 macOS 仍标未验）。
  - **核心读者入口收拢与 `experiments/drizzle-no-change-upgrade/` 原生 Windows 复跑**（`janvorwerk/drizzle-issue-6020@f82ce220` + `drizzle-orm`/`drizzle-kit` `1.0.0-rc.4`/`rc.5`，`Python 3.13.5` / `Node v22.23.2`）：已将 Cline 8.3 短路径绕过与 `GIT_CONFIG_GLOBAL=/dev/null` vs `NUL`（退出 `128`）收拢回写 `docs/decisions/long-tasks.md` L37；实跑 `drizzle-no-change-upgrade` 改前暴露 `--depth 1` 缺基线提交（退出 `128`）与精简 `env` 剥离 `SYSTEMROOT` 触发 Node `ncrypto::CSPRNG(nullptr, 0)` 崩溃（退出 `2`），修补 `run.py`（`build_isolated_env`）并补回归后 `run.py` 预期退出 `1`（`noChangeUpgradeFailures=2`），`test.py -v` 普通（`8.83s`）与 `python -O`（`8.67s`）均 **8/8 OK**，已回写 `experiments/drizzle-no-change-upgrade/README.md`。
  - **读者入口收拢与外部公开仓 `experiments/aider-git-receipt/` 原生 Windows 实测**（`Aider-AI/aider` `5dc9490b` vs PR #5846 `fc41b0bd` `Commands.cmd_git()`，`Python 3.13.5` / `Git 2.56.0.windows.1`，`25.51s`）：已将 Windows 隔离 `env` 保留 `SYSTEMROOT`（防 Node `ncrypto::CSPRNG` 崩溃）回写 `docs/decisions/verification.md` 规则 #8；实跑 11 组真实 Git 双仓矩阵复现全部 6 组核心行为（`sentinel` 100% 保持），实证相对 `-C .` 从 B 切换为 A、验证含空格目录与正/反斜杠引号行为及 `rev-parse` 8.3 短路径比对边界，已回写 `experiments/aider-git-receipt/README.md`（Windows 完整 `python -m aider` CLI/pytest 与 macOS 仍标未验）。
  - **外部公开 SvelteKit 仓 `experiments/svelte-refetch/` 原生 Windows 复跑与三处修补**（`davidbaranek/sveltekit-demo@7dea2077`，Git Bash / Node `v22.23.2`）：原样直跑依次暴露 `worktree add` 缺 `-c core.autocrlf=false` 致 `package-lock.json` SHA-256 静默退出 `1`（`16.04s`）、MSYS2 `SVELTE_TEST_TOOLS` 路径未转 `cygpath -m`、`server-check.mjs` 动态 `import()` 裸盘符报 `ERR_UNSUPPORTED_ESM_URL_SCHEME`；修补三处后 `replay-component.sh` 退出 `0`（`69.36s`）完整通过双版生产构建、`preflight`、`base-red`、`base-observe`、`patched-green` 与 `patched-server`，已回写其 `README.md` 与 `docs/decisions/verification.md` 规则 #2 及 L101（全应用浏览器与 macOS 仍标未验）。
  - **外部公开仓 `experiments/pydantic-request-capture/` 原生 Windows 复跑与三处跨平台边界**（`pydantic/pydantic-ai@be329c69` 与父提交 `66f10d85`，`uv 0.11.7` / `CPython 3.12.15` / `pytest 9.1.1`）：改前依次暴露 `uv 0.11.7` `--package pydantic-ai-slim --group dev` 报组未定义（退出 `2`，`17.34s`，改用根工作区 `--python 3.12 --group dev --group lint` `21.42s` 通过）、`replay.py` 剥离 `SYSTEMROOT` 触发 WinSock2 `OSError: [WinError 10106]`（退出 `1`，`1.22s`）及 `offline_guard.py` 全局拦截 `socket.socket.connect` 阻断 Windows `asyncio` `socket.socketpair()` 自管道（setup 失败退出 `1`，`24.66s`）；修补 `replay.py` 与 `offline_guard.py` 后完整三臂离线复跑退出 `0`（`60.74s`，`cleaned=True`，`guard_rejection_probes=2`，`fixed_capture` 2P / `old_capture` 2F+1E / `old_recording` 2P 假绿），已回写其 `README.md` 与 `docs/decisions/verification.md` 规则 #8（全套测试、hosted CI、远端 Cerebras 与 macOS 仍标未验）。
  - **跨指南页 `docs/16-building-agents.md` → `experiments/agent-framework-call-id/` 原生 Windows 二次边界验证**（`agent-framework-core==1.24.0` 与 `1.22.0`，`uv 0.11.7` / `CPython 3.12.15`）：改前按原 README `env -i HOME=... PATH=...` 剥离 `SYSTEMROOT` 在 `import asyncio` → `import _overlapped` 报 `OSError: [WinError 10106]`（退出 `1`，`0.21s`）；套用规则 #8 隔离环境与 `Scripts/python.exe` 后，`1.24.0`（`1.17s`）与 `1.22.0`（`1.30s`）均退出 `0`（`cleaned=True`，`all_assertions="passed"`，各 9 框架场景 + 4 无效 ID 拦截全通过），已回写其 `README.md` L68 与 `docs/16-building-agents.md` L173（Windows 固定主干 checkout、真实模型/代理与 macOS 仍标未验）。
  - **跨决策页 `experiments/ruff-import-consumer/` 与 `experiments/skills-linked-parent/` 原生 Windows 复跑**（`ruff 0.17.3`/`openai 3.46.0` + `skills@1.7.4`，`CPython 3.12.15` / Node `v22.23.2`）：`ruff-import-consumer` 改前虽退出 `0`（`10.01s`）但 `Path.write_text` 缺 `newline='\n'` 致三组 `after_sha256` 全部漂移，修补后退出 `0`（`11.56s`，`cleaned=True`）与 Linux `results.json` 3/3 逐字节一致；`skills-linked-parent` 改前因缺 `SYSTEMROOT` 触发 Node `ncrypto::CSPRNG` 崩溃（退出 `2`，`0.24s`），修补隔离环境后 `ordinary/install` 通过而 `dotfiles/install` 保持可读，界定 `#481` 为 POSIX 相对符号链接边界，已回写 `docs/decisions/verification.md` 规则 #4 与两处 `README.md`（上游全套与 macOS 仍标未验）。
  - **跨指南页 `docs/15-task-playbooks.md` → `experiments/vitest-worker-env/` 与 `docs/08-multi-agent.md` → `experiments/python-import-provenance/` 原生 Windows 复跑**（`vitest@4.1.11`/`5.0.5` + `vite@8.3.5`，Node `v22.23.2` / npm `10.9.8` / Python `3.13.5`）：`vitest-worker-env` 改前暴露 npm 10.9.8 `--prefix` `ENOENT` / Arborist `#loadPeerSet` `edgesOut`（`33.74s`，改用目录内环境变量 + `--legacy-peer-deps` `22.69s` 安装）与 `clean_env` 缺 `SYSTEMROOT` 致 Node 退出 `134`（`0.25s`），修补 `consumer_probe.py` 后 7/7 矩阵全过（`6.19s`，两项负例退出 `2`，`cleaned=True`）；`python-import-provenance` 原生 Windows 常规（`5.8s`）与 `python -O`（`9.66s`）均 4/4 通过，已回写两处 `README.md` 及 `docs/15-task-playbooks.md` L455、`docs/08-multi-agent.md` L449（上游完整套件、原数据库项目、native extension 与 macOS 仍标未验）。
  - **跨指南页 `docs/09-review-and-quality.md` → `experiments/uv-lock-revision/` 与 `experiments/zod-patch-defaults/` 原生 Windows 复跑**（`github/spec-kit@ec9a6f3b` + `uv 0.12.10`/`0.13.7` + `zod@4.6.7`，CPython `3.12`/`3.13.5` / Node `v22.23.2`）：`uv-lock-revision` 改前在 L120 因 `manifest.read_text()` 缺 UTF-8 报 `UnicodeDecodeError (gbk 0x94)`（退出 `1`，`7.92s`）且 L152 硬编码 `bin/specify`，修补后在线（`11.14s`）与 `--offline`（`10.13s`）全 13 步通过（`cleaned=True`），三组锁文件 SHA-256（`b92515b2f3f7` / `2b9da50f9844` / `b92515b2f3f7`）与 Linux 逐字节一致；`zod-patch-defaults` 零改复跑（`1.96s` + `0.20s`）与 `result.json` 逐字节一致，已回写两处 `README.md` 与 `docs/09-review-and-quality.md` L264（Docker、完整上游测试、TS 类型检查与 macOS 仍标未验）。
  - **跨决策页 `docs/decisions/verification.md` 规则 #4 → `experiments/typer-metavar-consumer/` 与 `experiments/pydantic-config-consumer/` 原生 Windows 复跑**（`fastapi/typer` 5 固定提交 + `pydantic==2.14.3`/`pydantic-core==2.50.4`，CPython `3.12.15` / `Rich 15.0.0`）：`typer-metavar-consumer` 改前在 L49 因单侧设 `PYTHONIOENCODING='utf-8'` 而父进程 `subprocess.run(..., text=True)` 漏传 `encoding='utf-8'` 报 `UnicodeDecodeError (gbk 0x80)` → `TypeError (NoneType)`（退出 `1`，`2.74s`），修补管道 UTF-8 与 Windows 最小环境键后 15 臂（60 次 CLI 调用）退出 `0`（`20.34s`，与 Linux `results.json` 逐项一致，缺参负例退出 `2`，`cleaned=True`）；`pydantic-config-consumer` 零改复跑（`0.74s` + `0.53s`）22/22 逐项一致（`cleaned=True`），已回写 `docs/decisions/verification.md` 规则 #4 与两处 `README.md`（macOS、Python 3.14.5、完整上游套件、shell completion 与递归泛型仍标未验）。
- **他仓采用**：**0**（尚未被外部项目采用）。
- **明确未验证 / 未评**：
  - **独立外部评审**：**未评（`UNREVIEWED`）**（本地 CLI 独立评审后端处于额度冷却期，未补跑亦未自评分）。
  - **POSIX `os.mkfifo` / `os.killpg` / `os.getpgrp` 分支**：在原生 Windows 上显式跳过，需在 Linux/macOS 环境复验。
  - **跨模型互不泄题双臂实验**：未执行；本轮仅验证改动后的指引在真实跨模块故障与外部开源仓上可执行并暴露/补齐了隐藏边界。
