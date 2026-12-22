# 遗留代码与大迁移：怎样选改法、保住原行为

**🟡 先确认目标版本仍支持必须保留的平台与行为，再让 Agent 用官方迁移器处理重复改写、补例外；先验真实消费者，再扩量。** 跨文件类型迁移保留完整分析范围，已有迁移 PR 接必要差量，不从头重写。选路以目标框架和当前版本为准，不以 Agent 能改多少文件为准。

## 起手提示：交目标、兼容要求和真实消费者

```text
在 [仓库] 完成 [旧状态 → 新状态]，保留 [必须兼容的输入、行为和数据]。
先核主干、工作树、在途实现、实际依赖版本和项目检查入口。
列出仍须支持的平台、调用入口与不可丢失的行为；目标版本不支持的先保留旧版，不用删除参数或关闭旧入口伪装兼容。
按下表选官方迁移器或项目既有工具；已有 PR 只接必要差量，保留主干新增功能。
先选一个真实受影响的消费者，记录原结果；试改后用同一输入核正常与失败路径。
列出已改、未改、警告与例外，覆盖明确后再扩量，最后验整合后的产物和消费者。
交回 diff、原生检查结果及未验项；不删断言、关闭检查或改消费者来掩盖兼容破坏。
涉及数据先用合成数据或获准副本验证恢复，不自动操作真实数据或生产。
```

**适用边界与双仓对照（2026-12-13）**：涉及公开 API／配置键／协议或外部调用方时，上方起手提示仅增约 `+3%` token 即可拦住“顺手改旧测试掩盖兼容破坏”：`Python-Markdown` 公开配置键迁移 `6/6` 探针与未改上游 `35/35` 单测全通，裸改臂篡改 3 份旧单测。**确认 0 外部调用方的单文件私有重命名应直接改，不套本清单**：`oil-ui` 私有重命名两臂 diff 一致，套清单徒增 `+65%` token。本组为 Python 双仓隔离实做，跨语言 codemod 与持久数据迁移未覆盖，他仓采用 0；明细见[决策页双仓归档](../research/2026-12-13-decisions-paired-trials-archive.md)。

## 按改动形状选路

| 任务 | 先让 Agent 做什么 | 扩量前确认什么 |
|---|---|---|
| 重复语法／API 替换 | 用目标版本官方 codemod；代表性文件试改后补规则外语义 | 已改、未改与警告清楚；零命中不等于没有旧调用 |
| 跨文件类型、引用或框架升级 | 先用框架迁移器／类型工具，保留项目要求的分析范围 | 开发、发布入口与真实返回值匹配；构建产物可运行 |
| 依赖大版本升级 | 先核所有仍支持入口的版本契约，再读跨版本指南、用当前包管理器更新声明和锁文件 | 主入口、辅助路径、复制客户端的真实请求都符合原目标；共享 pin 不破坏其他平台 |
| 接收旧迁移 PR | 固定当前主干和候选，只把所需差量接到当前主干；不顺手升级依赖或刷新锁文件 | 用整合后产物验目标行为，也验候选分叉后主干新增的行为 |
| 分阶段切换，多环境仍用不同版本 | 沿 alias、resolver、类型映射与 adapter 核实际 runtime | 每个支持入口对应预期版本；全部切完才撤旧版支架 |
| 公开 API／协议兼容 | 固定旧调用方、配置及协议版本，对照迁移前后 | 原生编译与真实行为都符合契约；自动回退不能证明新版可用 |
| 持久数据结构变化 | 沿项目受支持迁移器，先核写入者、事务与恢复点 | 失败恢复、重开后的业务行和后续读写都通过。新增约束时核[目标 schema、表和实际约束定义](../research/2026-11-10-migration-case-evidence.md#约束创建成功还要确认属于目标表)，再用一笔合成写入确认它确实拒绝预期的违规数据；同名或迁移退出 0 不算通过 |

## 为什么优先这些做法

**框架迁移器先行，Agent 补例外。** Angular 的 signal input 迁移会处理模板、host binding 和 TypeScript 引用，默认跳过不安全转换；不要为多改文件启用可能破坏构建的 best-effort。TanStack Query 的固定规则与历史用户反馈显示，codemod 能处理重复调用，但仍须核跨模块 query key 和自定义 hook；历史遗漏部分后来已修复，不当作当前版本缺陷。让 Agent 审查未改项、补语义和跑消费者，比要求它从零自由改写更合适。

来源：[Angular 官方迁移说明](https://angular.dev/reference/migrations/signal-inputs)、[TanStack 固定规则与夹具](https://github.com/TanStack/query/tree/a8af0e243af6f09d670ea2ec9849c4e3e3bc17ed/packages/query-codemods/src/v5/remove-overloads)、[真实用户的成功与遗漏反馈](https://github.com/TanStack/query/issues/6204)；原核实 2026-10-15，保留于[同题比较](../research/2026-10-12-development-maintenance.md#重复代码迁移语法规则类型分析与第二次执行)。

**先试真实消费者，再扩量；待迁声明与全部写入范围分开。** Claude Code 的 fan-out 配方适合先用少量文件调好任务，但跨文件迁移不能机械按文件或 tsconfig 拆开。Angular 的 `--path` 限定待迁的查询声明，目录外引用仍可能被分析和改写；`--analysis-dir` 则会裁掉分析，可能漏改外部引用。重叠配置保持完整，不靠删配置消除重复改写；迁移器报告成功后，仍须核实际 diff、构建和原消费者。

来源：[Claude Code 官方 fan-out](https://code.claude.com/docs/en/best-practices#fan-out-across-files)原核实 2026-10-15；[Angular 查询迁移范围](https://angular.dev/reference/migrations/signal-queries)与[跨配置迁移实测](../../experiments/angular-query-migration/README.md)核实 2026-11-11。

<a id="导入已换新运行时可能还没换"></a>

**导入路径换新，不代表运行行为已升级。** Sentry 的 React Router 迁移先通过兼容层维持旧 runtime，再按环境分阶段切新版本，并保留双版本测试与类型检查。让 Agent 给每个实际入口列出 runtime、adapter、允许 API 和检查命令；共享代码兼容所有仍支持的版本，全部切完再清临时支架。单版本升级不另加双矩阵。

来源：[Sentry 迁移指令](https://github.com/getsentry/sentry/blob/8891ab865ca741f83cbcd20349bd21c03ad92ffc/static/AGENTS.md#L30-L39)、[环境选择](https://github.com/getsentry/sentry/blob/9d75e921c32de2d4c122fbc5e4cff39d16175172/build-utils/react-router.ts#L8-L39)、[构建消费者断言](https://github.com/getsentry/sentry/blob/9d75e921c32de2d4c122fbc5e4cff39d16175172/build-utils/react-router.test.ts#L28-L162)；原核实 2026-11-03，固定源码复核 2026-11-08。

**验检查工具的实际规则，别只看绿灯。** ESLint 9→10 时，在原 CI 工作目录用项目入口分别对根和子包代表文件跑 `eslint --print-config <文件>`（同传 `--config` 时须将 `--config <路径>` 放在 `--print-config <文件>` 之前，否则报 `path::String required` 退出 2），再用一条已知违规核严重度与退出码。
v10 从各受检文件所在目录向上找配置，子包可能命中另一套规则：原需统一根配置时用共享模块从根配置导出或显式传 `--config`，保留有意的子包差异。须从 CI 和子包钩子各自工作目录复验：指定 `--config` 后相对 `files` 仍按工作目录匹配，且配置内 `files` glob 须写 POSIX `/`（Windows 下写 `subdir\\*.js` 在根目录也会静默失配）。

在 [ESLint 固定夹具](https://github.com/eslint/eslint/tree/4e6c4ac042e321da8fc29ce53ed03c86dcaa44a7/tests/fixtures/lookup-from-file)根对 `subdir/code.js` 实跑：9.39.4 默认报 `no-unused-vars` error／1；开启新版查找或 10.0.0 默认皆落回 warn／0，传 `--config ./eslint.config.js` 恢复 error／1（根 `code.js` 两版皆 error／1）。固定两绝对路径仅切工作目录时，v10 也从根目录 error／1（`[2]`）退为子包 warn／0（`[1]`），Windows 下 `files` 写 `subdir\\*.js` 同样落回 warn／0。
依据：[v10 查找规则](https://eslint.org/docs/latest/use/migrate-to-10.0.0#new-configuration-file-lookup-algorithm)、[Gutenberg PR #77215](https://github.com/WordPress/gutenberg/pull/77215)；2026-11-21 Linux／Node 24.22.3 与 2026-12-12 Windows PS 5.1／Node 22.23.2（`eslint@10.0.0` 需 `^20.19.0 || ^22.13.0 || >=24`）复跑一致。

## 共享依赖升级：先核是否还能保留原行为

**先画实际调用路径，再动共享版本号。** 主请求能构造、单个响应返回 200，都不能代替辅助请求、流式入口与复制客户端；SDK 的参数层、HTTP 层和服务端 API 版本要分别核。保留真实 SDK，只将网络传输替换成内存消费者，断言最终请求头、body 与失败行为，避免宽松 mock 隐藏迁移缺口。

```text
列出使用该依赖的主/辅助/流式/复制客户端与平台入口。
逐个标出运行版本、认证方式、必须保留的参数语义与现有测试。
先对同一输入跑旧版，再从真实SDK向内存transport发请求：
核真正发出的认证头和body、复制后第二次请求、失败是否错误重试。
目标API没有等价行为时，保留旧版或明确隔离候选，不静默删参数后宣称兼容。
```

Hermes 的 [SDK 2 候选](../../experiments/anthropic-sdk-migration/README.md#sdk2-current-candidate)实际经过 timeout 类型、认证、主/辅助/流式边界的逐层修复；仅改主 helper 会漏掉直接 stream。修好这些局部请求后仍不能更新全产品默认：新的 native API 不再支持非默认采样，官方也要求 Bedrock 旧模型保留旧 SDK/API。第三方网关能够序列化旧参数不等于它接受新版 API header。这类共享 pin 冲突先阻止扩量，不用换模型或删除功能降低原目标。

依据：[官方跨版本升级](https://github.com/anthropics/anthropic-sdk-python/blob/v2.3.0/MIGRATION.md)、[API 支持范围与参数变化](https://platform.claude.com/docs/en/api/migration-2026-10-21)、[真实需求 #142796](https://github.com/NousResearch/hermes-agent/issues/142796)、[Bedrock 原帖与后续对照](https://github.com/anthropics/anthropic-sdk-python/issues/2031#issuecomment-6796169642)（2026-11-13 源码与内存请求实测）。依赖的所有消费者都只有单一平台/简单类型变化时，不额外搭多平台矩阵。

## 接收旧迁移 PR：从当前主干接差量

**先固定当前主干与 PR head 两个提交，不把旧 PR 整棵树当新版。** 把两者分别记作 `base`、`candidate`（下列是占位 ref，先换成已核对的引用）。先查历史，再算分叉：

```bash
(
  set -euo pipefail
  git rev-parse --is-shallow-repository
  git merge-base base candidate
  # 若为浅仓，除区间提交外还须纳入 merge-base 与 --boundary 截断边界（及触达根提交的侧链祖先），全无交集才可信：
  shallow_file="$(git rev-parse --path-format=absolute --git-path shallow)"
  if [ -s "$shallow_file" ]; then
    revs="$({ git merge-base --all base candidate; git rev-list --boundary base...candidate | sed 's/^-//'; } | sort -u)"
    hits="$(printf '%s\n' "$revs" | grep -Fxf "$shallow_file" || true)"
    if [ -z "$hits" ] && [ -n "$(git rev-list --max-parents=0 base...candidate)" ]; then
      hits="$(git rev-list base candidate | grep -Fxf "$shallow_file" || true)"
    fi
    [ -z "$hits" ] || { printf '%s\n' "$hits"; exit 1; }
  fi
  # 确认有共同基线且区间及分叉边界均无浅截断后，再运行下面三条：
  git rev-list --left-right --count base...candidate
  git log --oneline base..candidate
  git cherry -v base candidate
)
```

```powershell
# PowerShell 5.1 (works in normal repos, Monorepo subdirs, and linked git worktrees)
$mb = @(git merge-base --all base candidate | Where-Object { $_ -and $_.Trim() })
if ($LASTEXITCODE -ne 0 -or $mb.Count -eq 0) { exit 1 }
$shallowFile = (git rev-parse --path-format=absolute --git-path shallow).Trim()
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (Test-Path -LiteralPath $shallowFile) {
  $shallowLines = @(Get-Content -LiteralPath $shallowFile | ForEach-Object { $_.Trim() } | Where-Object { $_ })
  if ($shallowLines.Count -gt 0) {
    $shallowSet = [System.Collections.Generic.HashSet[string]]::new([string[]]$shallowLines)
    $boundRevs = @(git rev-list --boundary 'base...candidate'); if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $candRevs = @($mb + $boundRevs | ForEach-Object { $_.Trim() -replace '^-','' } | Where-Object { $_ } | Select-Object -Unique)
    $hits = @($candRevs | Where-Object { $shallowSet.Contains($_) })
    if ($hits.Count -eq 0) {
      $roots = @(git rev-list --max-parents=0 'base...candidate' | Where-Object { $_ -and $_.Trim() })
      if ($roots.Count -gt 0) {
        $ancRevs = @(git rev-list base candidate | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        $hits = @($ancRevs | Where-Object { $shallowSet.Contains($_) })
      }
    }
    if ($hits.Count -gt 0) { $hits; exit 1 }
  }
}
```

**浅检出中两个 SHA 都存在、甚至 `merge-base` 退出 `0`，也不代表区间历史齐全；裸跑 `git rev-list base...candidate` 会把共同 `merge-base` 自身排除在外，门禁必须合并 `merge-base --all` 与 `rev-list --boundary`（含侧链触根时的祖先链）同 `--path-format=absolute --git-path shallow` 做精确 40 位 SHA 交集，禁用 `git log --format="%H %D" | grep grafted`。** 共同基线或其下方父链被浅边界截断会把已合入主干的旧侧链虚算进 `base..candidate`；交集非空或无共同基线时，在审查副本跑 `git fetch --deepen=<N> --no-tags origin <base> <candidate>` 至交集归零。
依据：[Git 浅仓库](https://git-scm.com/docs/shallow)、[`fetch --deepen`](https://git-scm.com/docs/git-fetch#Documentation/git-fetch.txt---deepenltdepthgt)、[`rev-parse --git-path`](https://git-scm.com/docs/git-rev-parse#Documentation/git-rev-parse.txt---git-pathltpathgt)；2026-11-21 Linux 实跑、[12-12 复验](../research/2026-12-12-migrations-shallow-cherry-windows-trial.md)、[12-13 三仓实测](../research/2026-12-13-migrations-shallow-boundary-plumbing-oss-trial.md)、[12-18 边界截断实测](../research/2026-12-18-pr-preflight-shallow-boundary-setext-and-worktree-redgreen-oss-trial.md)。

**提交历史只判断新旧 SHA；要不要接，查当前主干是否已保留该行为。** `git cherry` 的 `-` 仅表示历史有等价 `patch-id`，不证明后来未撤销或换行符一致（CRLF 与 LF 会同标 `-`）；`+` 不排除已 squash 或重写；合并提交本身会被略过。先用 `git show <SHA>`、`git diff --stat base candidate`（行尾敏感文件加核 `--quiet` 与 `--ignore-cr-at-eol`）并跑原回归；主干未保留才在独立检出接差量（单提交可用 `git cherry-pick <SHA>`）。变更日志可两边保留，代码冲突按行为和测试合并。

依据：[Git cherry 的补丁等价规则](https://git-scm.com/docs/git-cherry)。2026-11-21 Linux 用 cattrs 的[原 Decimal 修复](https://github.com/python-attrs/cattrs/commit/2e883761ca61b076c3de45a5d976952226347c2c)在两个临时基线实跑（换 SHA 接入与撤销后均复现误判）；2026-12-12 原生 Windows Git `2.56.0.windows.1` 在 `pallets/click`（合并提交被略、3 提交 squash 合并全标 `+` 而 `git diff --quiet` 退 `0`、cherry-pick 后 revert 仍标 `-`）与 `psf/requests`（`docs/make.bat` CRLF vs LF 标 `-` 而 `git diff --quiet` 退 `1`）复验，详见[实测记录](../research/2026-12-12-migrations-shallow-cherry-windows-trial.md)。以上仅验 Git 区分方法，库行为另按下方消费者跑。

### Python 库的发布验收：安装三个 wheel，让同一消费者说话

1. **各自构建基线、旧候选、整合三个 wheel。** 按源码提交、实际受检树与 wheel 的 SHA-256 核身份，不按生成的开发版本号推断候选更新；分开输出目录，每个新环境只装一个 wheel。用该环境的解释器核 `cattrs.__file__`（其他库换成相应模块），路径必须在该环境，不从工作树导入。两个 wheel 的版本字符串也可能相同。
2. **同一份新增行为检查＋同一份主干回归，分别跑三次。** 新行为在旧基线应因预定原因失败，主干保护则应在基线通过。不要从每个旧候选自己取“主干回归”，否则它落后的测试也会一起消失。
3. **只收“两列都绿”的整合包。** 收原始退出码、预期失败诊断、日志及包哈希，不能用观察脚本的“成功写 JSON”代替 pytest 结果。

| cattrs 的同一份测试 | 基线包 | 旧 PR 包 | 整合包 |
|---|---:|---:|---:|
| Decimal JSON／PyYAML 消费者 | 2 过、22 失败 | 24/24 | 24/24 |
| 来自基线的 msgspec typed-deque | 11/11 | 5 过、6 失败 | 11/11 |

[Windows／CPython 新读者回执](../../reader-tests/A-MIGRATION-CATTRS-DECIMAL-READER-20261114-u1.md)与 Linux 复跑得到同一矩阵（旧 PR 比基线少 6 个提交、多 1 个提交）。

从本仓根目录可直接复跑这三份公开源码与产物（Bash 4+、Git、CPython 3.12、uv；需下载公开依赖）：

```sh
bash artifacts/A-MIGRATION-CATTRS-DECIMAL-READER-20261114/replay_posix.sh
```

[脚本](../../artifacts/A-MIGRATION-CATTRS-DECIMAL-READER-20261114/replay_posix.sh)在独立临时目录输出 6 组日志及 `builds.tsv`；2026-12-12 已在 Linux 与原生 Windows Git Bash / `uv` 复跑。原生 Windows 若在 `%TEMP%` 遇安全软件瞬时锁 `uv-trampoline-*.exe`，重试即可。

## 怎样验收，什么时候停止扩量

<a id="公开-api库能构建旧调用方仍可能坏"></a>

1. **同一个消费者前后对照。** 保留输入、依赖选项、target 与断言；公开 API 的编译破坏和行为变化分开核。协议固定两代分别调用，不能用自动降级后的成功替代新版通过。
2. **先确认原生环境与源码完整，再按实际交付形态验收**：
   - **环境与路径**：checkout 失败或导入异常时先核缺失文件与解释器；Windows 用原生解释器和短路径，不用 WSL 替代。
   - **发行产物**：类型检查外须运行构建后入口；发布库从独立环境安装 wheel／tarball 测试，不用工作树导入代替（详见下方[跨模块发行产物隔离验收](#package-artifact-consumer-check)）。
   - **Runner 与持久数据**：换测试 runner 时单列环境、断言与覆盖率差异；数据迁移须重开并核业务行，不只看事务无报错。
3. **出现破坏先修，不降低原目标。** 规则漏改、消费者失败或主干行为丢失时停止扩量；缺依赖按项目方式准备，缺 UI／旧缓存验收就保留候选。已经写入新状态时先核恢复点与新增数据，反向应用依赖补丁不能恢复数据库。

<a id="package-artifact-consumer-check"></a>

**跨模块新增文件或子包时，工作树测试 100% 通过也不代表发行包可用。** 只要 `package.json` 的 `"files"` 白名单或 `pyproject.toml` 的 `[tool.setuptools] packages` 漏列新目录，工作树与 `PYTHONPATH=src`／仓内 `require('.')` 仍会从磁盘解析源码并报 `rc=0` 假绿；即使已打包安装，若父壳残留 `PYTHONPATH` 或在仓根执行，解释器仍会静默回退到工作树源码。按四步验收：

1. **先清旧构建产物再打包到仓外目录并留 SHA-256**：
   - **Node / TS**：含编译步骤的 `"exports": "./dist/..."` 包须先删 `dist/` 再构建（`tsc --noEmit` 与直跑源码的 `vitest` 在缺/旧 `dist/` 下仍报 `rc=0` 假绿）；分离 `git worktree` 中跑 `npm pack --pack-destination <out>` 遇到 `husky` `prepare` 报 `.. not allowed` 时传 `HUSKY=0`。**`pnpm` monorepo 含 `workspace:*`/`workspace:^` 子包严禁用 `npm pack`**（原样打入致消费者报 `EUNSUPPORTEDPROTOCOL`）或 `pnpm --filter <pkg> pack`（`pnpm@9.x` 报 `Unknown option: 'recursive'`），统一跑 **`pnpm --dir <pkg-dir> pack --pack-destination <out>`** 并核 `package/package.json` 零 `"workspace:"` 残留。
   - **Python**：跑 `uv build --wheel --out-dir <out>`（Windows 若遇 `uv venv` 瞬时锁可重试或回退 `python -m venv`）。
2. **在仓外空目录安装产物**：Node 在独立消费目录建最小 `package.json` 后跑 `npm install --offline --no-audit --no-fund <tgz>`（monorepo 互相依赖的子包把本轮打出的多个本地 `.tgz` 一起传入同一条 `npm install` 命令）；Python 新建独立 venv 并 `uv pip install --python <venv-py> <whl>`。
3. **先断来源归属再核编译后公开 API、多条件 `"exports"` 与类型声明**：
   - Node 运行时：单出口包核 `require.resolve('<pkg>')`／`import.meta.resolve('<pkg>')` 落在 `<consumer>/node_modules/<pkg>/` 内并验已增删导出与 `bin/`；**双模（ESM＋CJS）或子路径 `"exports"` 包须分别在 `"type": "module"` 与 `"type": "commonjs"` 两个仓外消费目录验收主入口与子路径**，且 CJS 必须断言 `require.resolve` 落进 CJS 产物目录（如 `/dist/commonjs/`），否则 Node 22 的 `require(esm)` 会把缺失的 `"require"` 分支静默放行成 `rc=0`。
   - Node 类型声明：在仓外消费目录用 `tsc --noEmit`（`"module": "nodenext"`、`"moduleResolution": "nodenext"`）验证导入与子路径类型（拦截 `.min.js` 缺 `"types"` 等运行时 `rc=0` 假绿），并**追加 `tsc --listFilesOnly` 断言所有 `/node_modules/<pkg>/` 下的 `.d.ts` 均位于 `<consumer>/node_modules/<pkg>/`**，防止目标包漏打 `.d.ts` 时 `tsc` 向上回溯父目录旧版 `node_modules/` 静默报 `rc=0`。
   - Python：清空 `PYTHONPATH` 并设 `PYTHONNOUSERSITE=1`，从仓外空目录断言 `Path(pkg.__file__).resolve().is_relative_to(Path(sysconfig.get_paths()['purelib']).resolve())`，再跑消费者与未修改上游测试。
4. **确认压缩包清单与哈希随修复变化**：未改清单或旧构建产物时，隔离消费者应报 `Cannot find module`／`ModuleNotFoundError`、命中旧 API 契约失败或暴露 `TS7016`／父目录类型泄漏；清 `dist/` 重建或补齐白名单重新打包后，文件数与 SHA-256 变化且隔离验收全绿。

**适用边界**：上述隔离产物验收四步覆盖纯源码与编译型 Node／TypeScript 包、多条件 `"exports"` 双模（ESM＋CJS）包、`pnpm` Workspace `workspace:*` 子包及纯 Python wheel；含原生 C/Rust 扩展编译的二进制发行包仍须按目标平台 ABI 单独构建验证。**依据**：[跨模块发行产物两仓实测](../research/2026-12-13-cross-module-package-artifact-oss-trial.md)、[真实上游 TS 构建实测](../research/2026-12-13-real-upstream-ts-build-and-jinja-oss-trial.md)、[多条件 `exports` 与 `tsc` 来源实测](../research/2026-12-13-exports-matrix-and-tsc-provenance-oss-trial.md)及 [Monorepo `workspace:` 打包实测](../research/2026-12-13-monorepo-workspace-protocol-pack-oss-trial.md)；核实 2026-12-13。

<a id="test-runner-named-config"></a>

**换测试 runner 时，验 CI 实际用的命名配置，不只跑默认命令。** 例如 Angular 的 `ng test --configuration ci`：从 `angular.json` 的 `test.configurations.ci` 读出 `buildTarget`，到对应构建配置核迁移前继承的 `styles`／`assets`、显式 `aot` 与覆盖项，再跑原 CI 命令。默认目标正确，不能替代命名目标通过。

2026-11-22 用官方 `SchematicTestRunner` 在同一上游夹具测三版迁移：`@schematics/angular@22.3.0` 默认目标保留样式与 `aot: true`，但仅覆盖 `watch` 的 `ci` 丢样式且 AOT 变 `false`；[前一提交](https://github.com/angular/angular-cli/commit/79620cf808406607d4aeb7b05ae561796eac4df7)仅恢复样式；[候选提交](https://github.com/angular/angular-cli/commit/5846b1857126c3b49d61cb7e2038e99247d51fb0)两项均保留。仅验生成配置与两断言，未跑浏览器或整套 CI；[#34405](https://github.com/angular/angular-cli/pull/34405) 当时未合入，[官方 Vitest 迁移指南](https://angular.dev/guide/testing/migrating-to-vitest)原核实 2026-11-10。

**核源码齐不齐，先对固定提交的完整模式清单，再查磁盘；不用为此补齐全部历史。**
- **列模式与筛特殊条目**：跑 `git -c core.quotepath=false ls-tree -r --full-tree <固定提交>`，确认目标文件均在磁盘；`-c core.quotepath=false` 防非 ASCII 路径八进制转义判缺，省略 `--name-only` 以先筛出 `120000` 软链接与 `160000` 子模块。
- **核普通跟踪文件内容（`100644`/`100755`）**：优先用 `git diff --quiet <固定提交> -- path/to/file`（`0` 一致、`1` 有改动），或对照 `git hash-object --path=path/to/file -- path/to/file` 与 `git rev-parse '<固定提交>:path/to/file'`（冒号后必用 POSIX `/`）。若工作树干净仍哈希不等，先查 `git ls-files --eol -- path/to/file`：上游存为 `i/crlf` 时 Windows `core.autocrlf=true` 会使 `hash-object --path` 规范化为 LF 误报，改以 `git diff --quiet` 或 `--no-filters` 为准。
- **Windows 软链接退化核查**：`core.symlinks=false` 下 `120000` 软链接会落盘为纯文本占位且对象哈希仍匹配，须核 `git config --get core.symlinks` 并按消费者实际用法另验。

原生 Windows（`core.autocrlf=true`、`core.symlinks=false`）在 `psf/requests`、`pallets/click` 与 `cli/cli` 浅克隆仓实测确认：`ls-files --eol` + `git diff --quiet` 可消除上游 `i/crlf` 哈希误报并保留改动退 `1`，无 `--name-only` 的 `ls-tree` 可检出文本占位软链与 `sparse-checkout` 缺项，`-c core.quotepath=false` 防中文转义判缺。**依据**：[Git ls-tree](https://git-scm.com/docs/git-ls-tree)、[hash-object](https://git-scm.com/docs/git-hash-object)、[换行规则](https://git-scm.com/docs/gitattributes#_end_of_line_conversion)与[三仓实测](../research/2026-12-12-migrations-source-completeness-windows-trial.md)（跨版本迁移合并与盲评未验）。

本页不适用于把纯内部重构统一升级成双版本兼容流程；没有持久状态的语法改写也无需数据库恢复演练。批量与并行只在迁移单元可独立接收时增加。

更多案例与边界见[历史实测、读者卡点与未验范围](../research/2026-11-10-migration-case-evidence.md)。
