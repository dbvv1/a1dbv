# 怎样让 Agent 自己验证，尤其是前端与 UI 任务

**🟡 复用项目现有检查，确认运行的是改后的代码，从原入口走完用户任务，失败就修复并重验，再交回版本、结果和证据。** 先打通这条路径；已有反馈足够时，不增加浏览器工具、验证 Agent 或停止 Hook。

**选能判错的真实观察对象。** 交互难点在外观，就让 Agent 直接看目标画面、比较并修改；在状态顺序，就给实际事件、日志或独立读回。单看截图不证明动作正确，单看测试总数也不证明操作成功。[本仓视觉 demo 与 Sortable 两臂的实际范围](../07-workflows.md#35-给完整任务让反馈决定下一步)表明两类反馈不可互相代替。新增独立复审前先明确哪种缺陷原检查漏掉，实际发现与已有检查重复时不算新增质量；[09 评审取舍](../09-review-and-quality.md#按风险选择评审层不默认逐层叠加)。

前提是获准的隔离测试环境、合成数据，以及项目要求的依赖和工具版本；不接真实账号或个人浏览器。先从项目指令、包配置和 CI 找启动、测试、类型／构建及提交前命令；已有命令缺输入或环境就明确卡点，不猜替代入口。

## 第一步：把目标和保留项填进这段任务

```text
目标：[谁从哪个入口使用，什么结果算完成]；保留：[原行为、兼容要求、失败后应保留的数据]。

先读项目约定、相关实现、测试和 CI，复用真实入口和检查。确认运行的是本次改动；修 bug 先复现，新增功能先定可观察结果。按原用户或调用路径实际操作、核结果及相关失败恢复，失败先分实现、检查与环境，再修复并重验受影响路径；必要回归缺失才补，原验收含义不变。

交付：最终版本、被测构建、实际命令及结果、路径与证据、失败／未验项。保留原始失败；权限或环境受限时记录阻碍与恢复条件，其余继续。
```

复制上面提示时，按本题把下表适用行一并带上，不抄全部专项检查：

| 这次要验什么 | 补给 Agent 的输入 |
|---|---|
| 修复或接收补丁 | 用同一失败输入和断言，旧版因原问题失败、新版通过；见[旧新实现](#已有补丁同一条回归要真正跑到旧新两份实现) |
| 界面或持久化 | 给原入口、前置状态、真实输入、目标视口／主题（外观）、重复／取消／恢复（相关时）；保存按契约重开或从测试后端独立读回 |
| 版本、环境或验证降级 | 给待验提交或含本次未提交改动的入口，用启动日志、进程或构建信息核身份；只能降级时保留较低层结果，写清原路径未验项 |

**按承诺选择证据，不按检查种类计数。** 没有 UI 改动就实际运行 CLI、库或 API；修交互 bug 时，同一条从真实入口运行的旧败新过回归可同时证明缺陷修复和所测用户路径，不必重复另跑一条等价流程。只改 UI 文件里的纯数据逻辑且仅交付该计算契约时，不必强制开浏览器；涉及真实焦点、宿主交互、视觉或持久化承诺才核目标路径。涉及原生输入法、系统弹窗和设备行为时回目标环境验。临时验收复用现有入口，长期防回归才接入测试套件；不为短修复先造框架。源码或相关配置在检查后又改了，就重验受影响路径。反馈因测试膨胀而变慢，先核[哪些检查实际保护承诺](../research/frontier/maintenance.md#verification-noise-vs-contract)，不要把删项导致的绿灯变快当等覆盖提速。

**🧪 交互任务反复靠人重建状态，先补可观察入口而非增加验证 Agent。** 游戏或复杂状态应用可让 Agent 用固定随机种子、可步进时钟、测试数据或测试专用状态直达入口复现；快速无渲染检查覆盖逻辑，再用实际画面与输入核产品体验。视觉变化给同相机／曝光的前后结果；新界面的可发现性则给验证者目标、不提前泄露点击路线，与已知路径回归分开。[Addy 的模拟发现](../research/frontier/readings/addy-observable-apps.md)、[Afterlight 的视觉迭代](../research/frontier/readings/afterlight.md)、[MIXI 的设备使用](https://github.com/dbvv1/a1dbv/blob/d34e69e03ac211d721e8d7ed44e3b5fbf7c691ec/docs/research/2026-12-25-frontier-practice.md#mixi)是一手案例（2026-12-25 核）；未做本仓对照。

**CLI 的退出码不能代替用户收到的诊断。** 改动警告时，分别核该出现和该静默的情形：如[同一事务日志正常达到目标和提前结束都退出 0](../research/frontier/maintenance.md#shared-finish-warning)，只看退出码会漏掉警告消失。增加开关时，用实际交付的宿主各跑一次生效路径和应维持原样的路径；`--help` 里看得到，不代表真的生效。见[两项新增 CLI 能力实做](#new-cli-feature-checks)。本仓链接检查器原先遇到畸形 URL 或编码 NUL 路径时 exit 1，却只给 traceback、没有 JSON；修后仍 exit 1，返回带文件／行号的错误并继续收集后续链接问题。原实现上的新增回归失败，修后 [14 项检查器测试](../../tests/test_check_repo.py)与直接消费者的 [4 项模板复制测试](../../tests/test_template_portability.py)通过（2026-11-04，云端 POSIX）；UTF-8／GBK／ASCII 重定向输出均核过，未测原生 Windows。

**测试报告是绿的，先核哪些必跑项真的执行。** 从改动列出必须覆盖的文件、用例或分片；核身份，也核终态。必需项出现在报告里却标作 `SKIPPED` 或 `XFAIL`，都不能算该行为通过；前者未验，后者须核哪一步按预期失败。[同一个真实评分器的例子](../22-agent-evaluation.md#required-vs-partial-score)：只看退出码，后续项目满分就可能掩盖必需项没有通过。

| 这个结果容易误读 | 先怎么核 |
|---|---|
| 按改动筛选、按失败缓存重跑 | 对照原日志和必跑名单；特别是修完收集／导入错误，显式补跑原报错文件，不只看 `pytest --lf` |
| 报告只有失败项，或报告总数看着正常 | 核原生收集／执行阶段；Playwright 同一次运行留全量报告，另留精简报告。全量仍被过滤时查 CI 中的 `PLAYWRIGHT_JSON_ONLY_FAILURES`／`PLAYWRIGHT_JUNIT_ONLY_FAILURES` |
| 分片报告成功合并 | 对照同一次 CI 的环境与分片编号，逐片核唯一产物和原测试 job；有缺片或重复片就只作排障 |

[实测反例与适用版本](#test-run-inclusion-evidence)包含 Vitest、pytest 和 Playwright，不代表所有版本同样表现。

**重命名或删除共享文件时，确认整树引用检查真的启动。** 检查器扫描整树，也可能先被变更文件规则跳过。用项目现有整树入口核未改的引用方，不为此重跑无关检查。[Apache Magpie 的 CI](https://github.com/apache/magpie/blob/94f36f38e3752755d76a70bcf3207b729e508b36/.github/workflows/pre-commit.yml#L260-L325)把全仓 Lychee 独立于 PR 差量的 prek，PR 和 main 都有独立执行步骤。用该项目真实入链、目标文件和离线配置做局部复跑：基线通过；仅改目标文件名时，`prek run lychee --from-ref <基线> --to-ref HEAD` 显示 Skip／退出 0，`prek run lychee --all-files` 则失败；CI 原 Lychee 命令也报告断链。2026-11-21 用 prek 0.3.5、固定 Lychee 0.24.2，未跑托管 CI。

**整套验收排队太久，先试两个相互隔离的重检查，不少跑检查。** 优先用项目原生并行器；需要 Git 历史的测试先补齐对象，不能只凭当前 SHA 或测试总数收结果。[本仓同提交的串行／双 worker 实跑](../../experiments/parallel-offline-validation/README.md#11-22-按现行检查重跑)中，四轮都通过相同的 24 阶段、584 次测试执行，验收中位 74.56 → 43.03 秒（含副本准备和清理）；浅检出的双 worker 也报 584 次但原历史夹具失败。只在不共享数据库、端口等可写状态时试；保留原入口作为最终兜底。

## 已有补丁：同一条回归，要真正跑到旧、新两份实现

**回归与修复在同一个提交里时，把候选回归放到旧实现上再跑一次。** 只跑旧提交自带的测试，可能根本没有覆盖这次错误。先在两个独立检出核版本；用同一输入与断言，确认旧版因目标行为失败、新版通过。若新测试依赖新 API 或新夹具，改用两版都支持的真实入口复现，避免把导入或启动失败算成检出原问题。

**先选最小但仍真实的检出形态。** 依赖 Git 索引或提交历史才用真实 Git 夹具或独立 worktree；这个公开扫描误报回归走非 Git 路径，只需两版扫描器和同一份测试。在本仓用 Bash＋Python 3.11+ 运行；浅检出只需取到下列两个固定提交，不必补全历史。

```bash
(
set -eu
old=06c5a774f2a45e401e09d9157e9eb9b604b3eedc
new=5f8b0b10e9e3fbf173253e2179afcab5cd06b193
tmp=$(mktemp -d)
if git -C "$tmp" rev-parse --show-toplevel >/dev/null 2>&1; then
  echo '请把 TMPDIR 设到 Git 仓库之外后重跑。' >&2; exit 1
fi
for rev in "$old" "$new"; do
  mkdir -p "$tmp/$rev/"{scripts,tests}
  git show "$rev:scripts/check_public.py" > "$tmp/$rev/scripts/check_public.py"
  git show "$new:tests/test_check_public.py" > "$tmp/$rev/tests/test_check_public.py"
  (cd "$tmp/$rev" && python3 tests/test_check_public.py \
    PublicScanTests.test_clean_and_placeholder_content_passes -v) || [ "$rev" = "$old" ]
done
)
```

读两份输出：旧版须实际运行 1 项、因把普通任务词误认凭据而失败；新版须同 1 项通过。脚本允许旧版非零，以便继续跑新版；缺文件、测试未执行、旧版也通过都不是修复证据。若要验安全覆盖，另给真实 CLI 输入应检出的合成凭据，核命中与脱敏。

**夹具要走哪条枚举路径，先核清楚。** 本仓扫描器在 Git 内只取索引文件：临时目录若位于另一仓库的未跟踪子目录，即使含文件也可能扫描 0 项。要验非 Git 回退路径，先用 `git -C <夹具目录> rev-parse --show-toplevel` 确认它不属于任何仓库，再运行原命令；要验 Git 路径，就核 `git ls-files` 中确有本次夹具。检查文件数／测试数和目标反例，0 项不是通过证据。临时目录的路径和编码也可能触发被测规则，按实际输出区分夹具问题与实现问题。

**让 Agent 检查另一分支或提交时，文件清单也要来自受检版本。** Bash 会先按当前工作树展开未加引号的 `*.py`；即使 `git grep` 指定了新提交，也可能只搜旧树已有的文件。先固定已更新的目标引用，再核目录清单；将路径模式整体加引号交给 Git。下面替换目录、后缀和搜索内容后运行，`glob` 的单个 `*` 只匹配这一层，需递归时用 `**/*.py`：

```bash
tree=$(git rev-parse 'origin/main^{commit}')
git ls-tree -r --name-only "$tree" -- path/to/scope
git grep -n -e '待查内容' "$tree" -- ':(top,glob)path/to/scope/*.py'
```

命中只说明选中的文件含该内容；无命中时先核目标文件确在清单中，再作结论。上述入口只读提交内容，不包括未提交修改。依据：[Git grep 的树对象搜索](https://git-scm.com/docs/git-grep)、[Git 路径模式与 glob](https://git-scm.com/docs/gitglossary#Documentation/gitglossary.txt-aiddefpathspecapathspec)，2026-11-16 结合真实跨版本核查实跑。

**依据**：[Git worktree](https://git-scm.com/docs/git-worktree)、[Git 索引枚举](https://git-scm.com/docs/git-ls-files)；[本仓误报修复与回归](https://github.com/dbvv1/a1dbv/commit/5f8b0b10e9e3fbf173253e2179afcab5cd06b193)。2026-10-30 在 POSIX 实跑旧败新过并复现未跟踪子目录 0 项问题；2026-11-21 复跑通过。

### 交互 bug：别只验完成后的画面

**等待状态错误时，先观察请求已在等待，再断言 UI 怎么表现。** 不要等“Loading 正确显示”才开始检查，否则旧版会变成超时，拿不到实际错误。SvelteKit [翻页案例](../../experiments/svelte-refetch/README.md#一条命令复跑原版和修正版)两版都能构建；同一断言在旧组件因等待时 Next 仍可点而失败，修后旧行保留、两按钮禁用、完成后显示新行，拒绝时进入原失败边界。

按案例的一条命令可重复取得原版失败原因、修后结果和两份构建回执；再按交付需要补真实浏览器。11-20 复跑的是编译组件、实际 handler 与独立 SSR；未复跑全应用浏览器，已有 Chrome 回执只覆盖此前修后正常路径。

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

**先保用户失败的时刻。** “加载中输入丢了”从可输入但数据未返回时开始；“关闭后不能重开”要走关闭→重开。已知静置后卡住，就[在实际结果状态等待并重新操作](../research/frontier/runtime-verification.md#restart-lifecycle-acceptance)，不能用连点代替。用角色、可访问名称或稳定 test ID 定位，等待业务状态；内部函数仅辅助诊断，用户路径仍用实际输入。已有 Storybook 就复用目标 story，静态构建不算交互通过；跨页、真实后端和桌面宿主继续回应用。[真实 Codex 项目的测试降级与补验](../research/frontier/runtime-verification.md#verification-fallback-boundary)说明，同一产品缺陷可让 helper 测试全绿、渲染组件测试明确失败。真实入口走完也要核[决定性断言](../research/frontier/runtime-verification.md#executed-step-verdict)：不可选择与尚未选中不是一回事，复用已有正确断言而不是增加重跑次数。详细顺序见 [23](../23-browser-verification.md#4-一次完整验证的顺序)。

**验「刷新后保留筛选」，分开看选择和实际数据。** 选两值 → 切到缺一值的数据（仍选中，但没有对应行）→ 切回（等表格稳定，对应行恢复）。再走一轮明确清除，确认回来也不会复活旧选择。这个顺序在 [AG Grid 36.3 的官方示例](https://www.ag-grid.com/examples/filter-set-data-updates/preserve-previous-values/typescript/)实跑：2008 选 Algeria 和 Argentina，2004 只剩 Argentina 的行，Algeria 仍选中；切回 2008 两国的行回来，重复并清除 Algeria 后只回来 Argentina。2026-11-23 云端 Chrome 实跑。该行为是[可选功能](https://www.ag-grid.com/javascript-data-grid/filter-set-data-updates/#preserving-previous-values)，不开不算旧版缺陷。

**验证“重载后应等首次操作才发送”时，保留能诊断失败、又不替用户激活页面的 trace。** 在新页面上先观察实际发出的请求，再走首次有效输入并核对请求内容；如果使用 Chromium 读取激活态，观察本身也不能产生手势。[Zoonk 的固定测试](https://github.com/zoonk/zoonk/blob/b0518420c08b087190dfc23323ba50f9fe4beb0c/apps/main/e2e/lesson-start-activation.test.ts)用 `userGesture: false` 的 CDP 查询，不用普通 `page.evaluate()` 读首次状态。

这条测试以前完全关闭 trace。[项目后续对照](https://github.com/zoonk/zoonk/pull/4016)：Playwright 1.65.2／Chromium 中，开 trace 且录 DOM 快照时 3 次均在首次激活断言失败；仅去掉快照时 10 次均通过，仍有操作、控制台和画面帧，但该 trace 没有 DOM 快照和网络日志。项目最终仅在此文件设 `trace: { mode: "on-first-retry", snapshots: false }`，最终设置单跑 1 次通过。[上游问题](https://github.com/microsoft/playwright/issues/44119)关闭是归档，不是修复发版。一手项目对照，2026-12-31 核；换版本或浏览器先重验，不必关掉全套追踪。

**确认实际构建，再分一次验收与持续回归。** VS Code 验未合入修改须选含改动的 `--dev` 检出，准备匹配 Electron／开发构建；默认已安装 Insiders（缺失才 Stable）不是该修改的证据。Next.js 仅改测试也以前置构建最新为条件，源码改动或切分支使产物过时就先重建。借的是入口核对方法，不照搬其他项目命令。

**生成器新增运行时输入时，分开验构建缓存键和精简检出。** 固定工具版本，在旧、新检出各只改同一输入，比较各自改动前后的键；再按两版输入清单各建稀疏副本，从原入口跑生成器，别用完整检出兜底。[cmux #51503 的固定对照](https://github.com/manaflow-ai/cmux/compare/d2801c92e5465196e94fb4d4ee3d77f5fe2ae240...f44e27ad0915190c8c368f69e866d5a882f93783)只给协议 JSON 加一行空白：旧键不变，候选键改变；按两版 `--inputs` 检出后，Bun 1.4.4 的生成器旧版缺文件退出 1，候选写出两个 TypeScript 文件并退出 0。仅验输入和生成器，未跑整包构建、缓存上传或 CI；候选核对时未合并。

**生成结果能显示出来，还要核消费者读到了什么。** release-please 的真实双标记配置能生成标题，17.6.0 却读不回；单组标记和已修库 17.11.2 对照通过，但当前 Action v5.0.0 仍打包旧库。复用[离线往返示例](../../experiments/release-title-roundtrip/README.md)，断言版本号与组件名，而非只验没有异常。依据为作者 10-30 复盘、官方固定产物及本仓 10-31 模块实跑；未执行远端发布。

### npm 包交付：安装实际 tarball，再验调用方

**修改 `exports`、`types`、`files`、构建或 CLI 入口时，验真正交给使用者的包。** 工作区引用可能读到发布包没有的文件；`npm link`、打包清单或 `--help` 成功，都不能代替承诺的 import、类型或 CLI 行为。普通内部逻辑改动继续原测试，不要求每次重新打包。

1. **查已发版本，直接取包；验本地候选，沿真实发布流程打包。** 前者用 `npm pack <包名>@<明确版本> --pack-destination <绝对临时目录> --json`，不在 main 重建。后者看发布工作流由谁生成 tgz，不是看谁上传：用 npm 打包的项目可运行 `npm pack --pack-destination <绝对临时目录> --json`；用 pnpm 打包的工作区则在依赖就绪后运行项目固定版本的 `pnpm --filter <包名> pack --pack-destination <绝对临时目录>`。先按项目约定构建；prepack 已负责构建就不重复。只取或打包，不执行发布。
2. **在仓库外安装这一个 tgz。** 用返回的实际文件名，在新的消费者目录初始化 package.json，再用目标消费者的包管理器安装；npm 例：`npm install "<tgz绝对路径>" --no-audit --no-fund`。把占位换成实际值，含空格的路径加引号。核安装身份和依赖实际解析版本，不从工作区直接导入。
3. **运行原承诺，再核失败来源。** 按消费者配置执行 CLI、import 或类型检查；声明问题保留 `skipLibCheck:false`，区分目标诊断、缺编译器与启动错误。只查已发包的声明时可按授权用 `--ignore-scripts`；候选若依赖 prepack 生成文件，跳过它会改变受测对象。必须执行的步骤受限就留作未验。

**两种容易验错的包：**
- **重新打包改变了结果。** Nacre 的[发布工作流](https://github.com/nacre-work/nacre/blob/53cdf93a44a130df5ecab18d320831c9a765b467/.github/workflows/release.yml#L197-L213)由 pnpm 生成 tgz；[维护者复盘](https://github.com/nacre-work/nacre/blob/53d4626b397363c9786df4321b7027f082e2380f/docs/releasing.md#why-not-a-bare-npm-publish-from-the-package-directory)记录了绕开这个打包步骤的旧版。取 0.14.3 的 CLI／SDK 两个真实工作区包和同一份已发 CLI 构建产物，在隔离工作区只换打包器：npm 11.21.3 保留 `workspace:*`，仓外 npm 安装报 `EUNSUPPORTEDPROTOCOL`；项目固定的 pnpm 10.34.5 写出 SDK `0.14.3`，**同一个 npm 消费入口**安装成功。直接取公开发行包复核，CLI 0.14.3 同样装失败，0.15.0 装入 SDK 0.15.0。前一组解释打包器之差，后一组才回答用户拿到什么。local-measured，2027-01-01（北京时间），安装均禁用生命周期脚本，未运行完整构建、发包或连接服务；机制见 [pnpm 工作区依赖转换](https://pnpm.io/10.x/workspaces#publishing-workspace-packages)。
- **能安装，声明仍不可用。** Miniflare 固定 beta 的严格 TypeScript 消费者在已安装声明中报 `./shared` TS2307；tgz 确实缺文件。保留其他诊断另列，不关闭库检查，也不据此推断运行时好坏。[原读者实跑与包身份](../../experiments/miniflare-release-consumer/README.md#新读者的真实包消费)，2026-11-08；[npm pack](https://docs.npmjs.com/cli/v11/commands/npm-pack/)与[生命周期](https://docs.npmjs.com/cli/v11/using-npm/scripts/)原核实 2026-11-05。

## 失败后修实现，不把契约修没

元素改名就对照需求修定位；缺服务先核启动对象和可达性；数据串用或时序竞争用隔离夹具与原 trace 查顺序。新增 skip／fixme、删触发步骤、降低断言或不断加重试不能算修好；跳过及重试才过单列。旧预期确实过时，先写需求依据，再验新结果。缺的是产品判断，就给可比样品让使用者判断。

**从上一位 Agent 接到“已定位根因”时，先找能支持它的观察，而不是直接按结论改。** 原失败时刻、版本和日志仍要能取到；对缺证据的解释，只做能区分它与竞争原因的检查，若无法成立则放宽调查范围，不因上一位写了明确函数名就限定搜索。若已知原故障回归足以判错，不必重做调查。DistDebug-Bench 以同样 6 个故障、同一修复执行配置比较：不给诊断、给低覆盖诊断、给高覆盖诊断，触及参考原因代码块分别为 2/18、0/18、9/18。诊断错误甚至可能比不给更差；这里的评分并未验证补丁能修好实际行为，诊断组事后按金标选择。属于一手小样本、未本仓试用（2026-12-30 核，[原数据与边界](../research/frontier/runtime-verification.md#falsifiable-cause-check)）；复杂问题继续看[原故障与诊断假设](../17-troubleshooting.md#当前最高水平原故障诊断假设与修后验收连起来)。

**🟡 检查器或预期可疑时，用应通过与应失败的最小样本走同一真实入口。** 正例通过，反例须因目标断言失败，而非启动错误；再按契约、版本核预期来源。SpiceScript 曾把不满足“结果应为空”的 `SELECT 1` 判为通过。已有检查够用就不加环节。

<a id="verify-reference-output"></a>

**参考实现也要对契约验一次；升级参考工具不算复验。** 把有争议的用例缩到能独立推导预期，再比较实际输出，留工具版本和源码标识。只替换受影响用例的参考结果，原产品回归继续跑。以 [Turso 的窗口聚合用例](https://github.com/tursodatabase/turso/issues/10906)为例，第 2 行应把空串、逗号和 `éa` 拼成 `,éa`。将原 SQL 的 `quote()` 换成 `hex()`，保留损坏的 UTF-8 字节：第 2 行应为 `2CC3A961`，两个发行版实际都是 `C3A961`。把输出写入文件后用 `diff -u expected actual` 验这组窗口，在 SQLite 用 `sqlite3 --version` 同时记版本和源码标识。

2026-11-22 Linux 实跑同一 SQL：SQLite 3.50.4 和 3.54.1 都退出 0、各错 6/8 行；构建 [SQLite 修复提交](https://github.com/sqlite/sqlite/commit/88c7cc0a27b338b17b011edf16a21b3e97f66899)（源码标识 `2f794cf18a…`）后 8/8 行匹配。此次验了参考输出，未运行 Turso 或 SpiceScript。

<a id="incremental-fresh-buildinfo"></a>

**怀疑 TypeScript 增量检查漏报时，只换缓存，对比同一份源码。** 用项目锁定的编译器和原配置跑 `tsc -p .`；再运行 `fresh=$(mktemp -d) && tsc -p . --tsBuildInfoFile "$fresh/check.tsbuildinfo"`（两处 `tsc` 都替换成项目原入口）。若配置本来就是 `noEmit: true`，可直接在当前目录比较；若会生成 JS、声明或映射，为避免改写正在验收的产物，在含相同源码、依赖及原增量状态的临时副本做两次检查。[这个参数](https://www.typescriptlang.org/tsconfig/tsBuildInfoFile.html)只换构建信息的位置，不重定向编译产物。这里的命令用于 `-p`，不是 `-b`。

**为什么这会改变验收：** [TypeScript #65616 的原夹具](https://github.com/microsoft/TypeScript/issues/65616)使用 `noEmit: true`。TS 5.9.3／7.0.2 沿用旧缓存时均漏报未用导入（退出 0），改用空缓存后分别报 TS6133／TS6196（退出 2／1，2026-11-22）。2026-12-31 用同一源码复跑 5.9.3：原配置没有生成 JS；在允许输出的对照配置中，换空缓存后同样报错、原缓存字节未变，却改写了已有的 `dist/main.js`。**检查失败不保证旧产物原样保留。**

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

- **变更关联筛选漏跑（`vitest related`）**：做范围筛选、名称匹配或分片前先列出必跑用例清单并核对回执。[Vitest 5.1.0 公开夹具](https://github.com/vitest-dev/vitest/issues/11917#issuecomment-6965855322)中全量 7 项通过（6 项依赖同一文本），但 `vitest related data/value.txt --run` 退出 `0` 时仅跑了 2 项 Node 测试，漏掉 happy-dom／jsdom 下 4 个 `?raw` 与 eager glob 用例，须按文件名显式补跑（2026-11-21 复跑）。
- **收集报错恢复后 `--lf` 漏跑（`pytest --lf`）**：修好上一轮导入或收集错误后，必须按原报错文件路径显式执行 `python -m pytest -v <文件路径>`。[pytest #15398 夹具](https://github.com/pytest-dev/pytest/pull/15398)在 pytest 9.2.0 实测：先出 1 失败 + 1 收集错误，修好后 `--lf` 退出 `0` 却只重跑了那 1 个失败项并清空缓存，漏跑曾收集失败文件的 2 个用例（2026-11-23 复跑）。
- **报告过滤伪装成“0 用例执行”（Playwright `onlyFailures`）**：核对必跑名单时同时挂载完整 `{ outputFile: "full.json" }` 与排障用 `{ outputFile: "failures.json", onlyFailures: true }`；若显式设了 `onlyFailures: false` 仍为空，检查 CI 环境变量 `PLAYWRIGHT_JSON_ONLY_FAILURES=1` 或 `PLAYWRIGHT_JUNIT_ONLY_FAILURES=1` 是否覆盖了配置（见[官方 reporter 文档](https://playwright.dev/docs/test-reporters#report-only-failures)与[公开对照](https://github.com/qa-gary-parker/poc-playwright-reporter-size)，Playwright 1.65.1 实测）。

**分片 CI 先核输入齐不齐，再读合并报告。** 按同次 CI 的矩阵逐片核对产物（环境、分片编号）和原测试 job 的结果；缺片仍可合并排障，不作完整验收。Playwright 1.65.1 实跑：只交 1/2 仍合并退出 0；交两份同一个 1/2 的 blob，总数也能报 2，却只列出 A、不含 B。核实 2026-11-22：[官方漏片回归](https://github.com/microsoft/playwright/blob/v1.65.1/tests/playwright-test/reporter-blob.spec.ts#L360-L412)、[cBioPortal 保留分片退出并另查漏片的 CI 改动](https://github.com/cBioPortal/cbioportal-frontend/pull/5559)（其缺片检查按数量，不证明逐片配对）。

**摘要完整，不等于测试已经执行。** pytest-receptor 1.2.2 及固定 main 的实测中，收集期的 SyntaxError／ImportError 没有执行测试，compact 终端和完整、哈希有效的 JSONL 却都计为 `executed=1, failed=1`；已有一项被收集时，还会显示貌似合理的 `1 of 1 executed`。pytest 仍返回 exit 2、保留 collect 阶段，不是假绿。核交付数量时沿用原生输出与实际运行阶段，不把“已收集”写成“已执行”；[实测字段与原复现入口](../research/2026-11-01-pytest-receptor-counts.md)（2026-11-01；Linux／Python 3.12.14／pytest 9.1.1，未测模型收益）。

<a id="new-cli-feature-checks"></a>

**新增 CLI 能力实做（2026-11-23，Linux）**：

- **Node.js 新增超时开关**：[原改动](https://github.com/nodejs/node/pull/66138)、[固定发行版及其检查](https://github.com/nodejs/node/blob/v26.11.0/test/parallel/test-process-timeout.js)。用官方 v26.11.0 的 `node --process-timeout=1s -e '<脚本>'`：即时输出仍退出 0；待定时器、同步忙循环在输出就绪标记后均退出 124，标准错误分别指出仍活跃的定时器、当前执行栈。v26.10.0 拒绝新参数，不算旧缺陷。Electron [同类宿主的集成改动](https://github.com/electron/electron/commit/6bcbfc55a2755da1148a4fe28a20e3094d6b4280)曾出现参数已接受、看门狗却未启动。
- **Ruff 新增 TC010 修复动作**：非作者照本页用 [官方夹具](https://github.com/astral-sh/ruff/blob/0.17.6/crates/ruff_linter/resources/test/fixtures/flake8_type_checking/TC010_2.py#L16)的运行时类型表达式，给同一输入加了一条应保持不变的合法声明。用 `ruff check --isolated --no-cache --preview --target-version py312 --select TC010 --fix` 指向独立副本：0.17.6 恰修一处，合法声明原字节不变；Python 3.12.14 加载结果并核两项类型约束。0.17.5、以及不带 `--preview` 的 0.17.6 都只报诊断，不改文件。非读者重跑三组结果一致；[官方发布说明](https://github.com/astral-sh/ruff/releases/tag/0.17.6)列为预览。这两项证明新增 CLI 路线可照做，不替代 UI 实做、完整上游测试或在读者项目中采用。

- [项目方法与实际入口](../07-workflows.md#2-标准节奏探索--计划--实现--提交-)、[Willison 的实际运行实践](https://simonwillison.net/guides/agentic-engineering-patterns/agentic-manual-testing/)；沿用 2026-10-25 选择，原文重核 10-26。
- [Playwright 用户可见行为](https://playwright.dev/docs/best-practices)、[Storybook 交互测试](https://storybook.js.org/docs/writing-tests/interaction-testing)、[healer](https://playwright.dev/docs/test-agents#-healer)与[Trace Viewer](https://playwright.dev/docs/trace-viewer)，核实 2026-10-26。[GitButler 按需 UI 修订](https://github.com/gitbutlerapp/gitbutler/commit/d44d5f6382a9c8719c0873ab3d9250c2c2661adf)说明可先查当前组件再开 story。
- [VS Code 固定 Skill](https://github.com/microsoft/vscode/blob/6ba33e0ca0954b1ca03607d016f4b90768b32732/.github/skills/validate-ui-scenario/SKILL.md)、[Next.js 构建前提](https://github.com/vercel/next.js/blob/f922205f9e860de24673269f81dea51e9e33b0cb/AGENTS.md#L73-L107)，核实 2026-10-28。本仓[并行检查候选](https://github.com/dbvv1/a1dbv/commit/144409dcd3e507520157d9e3a939c6ccd50f4218)同日核过被测提交、Linux 离线结果与发布内容。
- [Maka 组件续改](../23-browser-verification.md#先让真实组件接住续改再验完整应用)：旧候选同组 5 项失败，修后 82 项及 4 个 Chrome play 通过；假服务＋真实组件，真实后端／Electron 未验，MCP 未调用。[Memos 匿名页](../collaboration/local-jobs/A-MEMOS-BUILT-SMOKE-001.md#已完成范围)验浏览器路径、网络／SQLite 和实际导出 PNG，owner 写入未验。（2026-10-25 实试）。
- [SpiceScript 正反探针](https://github.com/spiceai/spiceai/pull/15674)、[Turso 原问题](https://github.com/tursodatabase/turso/issues/10906)及[定向修正](https://github.com/tursodatabase/turso/pull/10942)，核实 2026-10-28；[V2EX 使用反馈](https://www.v2ex.com/t/1248370)（重核 2026-10-26）。
