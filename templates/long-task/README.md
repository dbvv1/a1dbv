# 长任务验收记录模板 🧪 试用

> 依据本仓库校验器实现与合成回归（核实 2026-10-10）；目录内示例任务、版本与步数均为合成夹具数据。

## 适用范围

**需要机器核对验收时，可用独立 spec 与 report；已有任务记录足够就继续复用。** 先按当前需要选入口：

| 当前需要 | 选什么、从哪里开始 |
|---|---|
| 单行修复、改错字、小型只读查询 | 直接跑相关检查并附结果，不建立这套文件 |
| 跨会话、多条验收或并行 worker | 用独立 spec 约定完成条件、report 记录对应版本结果，先跑下方正反例，再按[使用步骤](#使用步骤)填真实记录 |
| 中型任务只需核验收与证据 | 保留必要项目，省略 checkpoints、workers 和预算字段 |
| 冻结实验条件后交给指定执行者，并核输入／输出范围 | 用[薄中转任务包](#relay-validation)；普通生产协作仍沿现有任务记录与运行约定 |

**这个工具判断的是记录一致性，实际测试、独立代码审查、需求验收、安全评估与生产放行仍按项目要求执行。** 基础校验器不运行 JSON 中的任何内容，不打开证据路径，不发网络请求、不调用模型，也不启动或管理 worker；它不证明代码正确或模型长时自主能力。

**依据**：本仓校验器设计与分流规则（2026-10-10）。

## 快速试跑

从仓库根目录执行（只需 Python 3 标准库）：

```bash
python3 scripts/validate_task.py \
  templates/long-task/task.example.json \
  templates/long-task/fixtures/report.passing.json
# exit 0: complete

python3 scripts/validate_task.py \
  templates/long-task/task.example.json \
  templates/long-task/fixtures/report.false-complete.json
# exit 1: incomplete（这是故意失败的合成用例）

python3 -m unittest discover -s tests -p 'test_validate_task.py' -v

# 若由长程波次运行器产出绑定 Git Tree SHA 的验证收据（见 docs/20 §7.3 与 docs/21 §2），可直接加 --tree-receipt（及可选 --worktree <git-wt> 实时防测后改码）核对；
# 传统 report 模式另可加 --verify-evidence <dir> 核对 checks[*].evidence.ref 真实落盘文件：
# python3 scripts/validate_task.py --tree-receipt --worktree <git-wt> <spec.json> <tree_receipt.json>
# python3 scripts/validate_task.py --verify-evidence <artifacts-dir> <spec.json> <report.json>
```

随附 unittest 覆盖通过与失败的 CLI 返回码、错误 JSON、字段类型、重复 ID、漏验收、旧版本证据、未知状态、子任务阻塞和预算停止。先确认这组正反例符合预期，再填真实任务记录。

**依据**：校验器确定性回归 [test_validate_task.py](../../tests/test_validate_task.py)（2026-10-10）。

## 使用步骤

1. **先写可观察的完成条件。** 复制 task.example.json，每个 acceptance ID 对应一个或多个固定 check ID；例如“接口兼容”同时要求回归测试与空页检查，就不能只报其中之一。
2. **由任务负责人审阅并保存独立 spec，结果另写 report。** 将 spec 的受审版本保存在评审过的提交等载体中；需求或 worker 计划改变时，先审变更，再更新 spec_revision，保留失败验收项。
3. **实际执行检查，把日志或截图绑定完整工作版本。** report 的 revision 标识本次被检查的状态；Git commit 只标已提交内容，有未提交改动时还需能区分完整工作状态的版本标识。代码或产物再变更后，旧证据不能冒充当前证据。
4. **只登记需要恢复和接收的状态。** worker 开始前登记到 spec.workers，恢复会话时读回 spec、report 和证据；checkpoint 只记关键可恢复阶段，不逐步登记。预算停止时写明 stop_reason 与未完成项，后续增加预算由负责人决定。
5. **校验记录，再核真实证据和需求理解。** 用独立 spec 校验 report；只有 result=complete 表示这份记录满足约束，负责人仍须确认检查确实执行、证据真实存在、需求被正确理解。

**复用旧结果时，保留原版本与适用范围，不重贴版本标签。** 本校验器严格要求整份报告的 revision 匹配，尚不实现按检查范围复用；未受影响结果可留在既有交接中，写明原版本、范围和复用依据，不改旧 evidence.revision 冒充当前运行。

**依据**：校验器实现契约与证据复用边界（2026-10-24 更新）。

## 格式约定

所有 ID、description、revision、ref 都必须是非空字符串；数组、对象、整数严格检查，布尔值不作整数。未知字段、未知状态、重复 JSON 键和重复 ID 会报 invalid，避免字段拼错却静默通过。

### Spec：事先评审的约定

- task_id：任务标识
- spec_revision：约定版本；报告必须相同
- acceptance：非空数组，每项为 id、description、checks；checks 是非空 check ID 数组。acceptance ID 在该数组中唯一，check ID 在整个 spec 中唯一
- checkpoints、workers：可选的 ID 数组，各自数组内唯一；省略表示没有登记项目。登记的每项都必须在报告中出现
- max_steps：可选正整数。先约定一步的含义；它是记录约束，不会控制执行或自动计费

### Report：某个工作版本的结果

- task_id、spec_revision：必须与 spec 相同
- revision：本次检查的工作版本字符串
- status：complete / running / blocked / failed；只有 complete 可通过
- stop_reason：completed / in_progress / blocked / failed / budget_exhausted；只有 completed 可通过
- checks：数组，每项为 id、acceptance_id、status，以及可选 evidence
  - status：passed / failed / blocked / not_run；所有规定的 check 都必须 passed
  - evidence：passed 时必须提供，包含 revision 与 ref；revision 必须等于报告 revision，ref 为日志、截图或检查记录的位置字符串
  - 其他状态可以没有 evidence；若提供，也必须格式有效且版本匹配
- checkpoints、workers：可选数组，每项为 id、status；status 为 complete / running / blocked / failed / not_run。每个已登记项目必须 complete；报告新增的未登记项目也会阻止通过
- steps_used：非负整数；spec 有 max_steps 时必填，超过 max_steps 阻止通过。**恰好达到预算且真实完成可通过；因为耗尽预算而停止不是完成**

未登记 check、错配 acceptance ID、缺 check、缺证据、证据版本过期、未完成 checkpoint/worker、未报告已登记项目都会阻止通过。失败记录中仍可写 status=complete，但会因其他条件被拒绝；这正是 false-complete 合成样例演示的情况。

## 输出与退出码

**先按退出码区分“记录未完成”和“输入无效”，再沿 issues 定位问题。** 正常调用输出 JSON：result、issues（code / path / message）、scope=record_consistency_only。

| 退出码 | 结果 | 下一步 |
|---|---|---|
| 0 | complete，记录满足约束 | 核真实检查与需求结果，再按项目流程接收 |
| 1 | incomplete，格式有效，但有缺失或未完成条件 | 按 issues 补剩余工作或缺失记录，保留原失败 |
| 2 | invalid，文件不可读、JSON 错误或格式无效 | 修正输入路径或格式，再校验 |

CLI 参数用错时由 argparse 输出帮助到 stderr 并返回 2；--help 返回 0。结构化 JSON 适用于提供了两个路径的校验调用，工具不会写回输入文件。

**依据**：`scripts/validate_task.py` 实现契约。

## 信任边界与坑

**让可信 CI 或独立评审从受审 spec、真实运行记录生成 report，并抽查 ref 是否对应实际检查。** 校验通过只能关闭记录一致性这一项，下面这些责任仍由执行者和接收者承担：

| 要保住的判断 | 采用时怎样处理 |
|---|---|
| spec 未被随意改成“通过” | 保留受审版本与独立评审。“冻结”是流程约束，不是签名或密码学权限边界；独立传入 spec 防报告单方面遗漏必需 ID，无法阻止有写权限者同时篡改 spec 和 report |
| 日志、版本与完成声明真实 | passed、complete、steps_used、revision、ref 都是提供者声明。工具不识别伪造日志、只改版本标签、未登记的真实 worker 或未更新 revision 的源码变化，也不检查证据文件存在及内容正确 |
| 真实预算与效果 | 工具不计算 token、费用、耗时或成功率，也不限制实际执行预算。比较模型／工作流时另固定任务、真实运行、成本和失败归因，见 [19 实测记录](../../docs/19-experiments.md) |
| 公开内容安全 | 公开示例不放生产密钥、私人日志或公司代码；报告通过不替代实际验证或公开内容检查 |

**依据**：关联参考：[07 工作流](../../docs/07-workflows.md)、[09 评审与质量](../../docs/09-review-and-quality.md)、[校验器源码](../../scripts/validate_task.py)。

<a id="relay-validation"></a>
## 薄中转任务包与回传校验

**当前交付是校验器，不是自动执行器。** [validate_relay.py](../../scripts/validate_relay.py) 只读取受审任务包与选定快照，输出 JSON；不会安装、联网、调用模型、运行验收命令或派发任务。核实 2026-10-20。

本节是冻结条件的实验交接示例，负责人定义比较条件，执行端保存原始产物和回传；实际执行者为指定模型。普通生产协作按[运行细则§2.2](../../docs/collaboration/operations.md#22-本地模型协作普通生产与专项验证)，不受本示例的薄中转分工限制。校验器本身不连接模型，客户端名称也不证明模型身份。

### 格式与信任锚

完整例子是 [task](relay-task.example.json) 和 [return](relay-return.example.json)，全部为合成数据。任务必填：

| 字段 | 含义与校验 |
|---|---|
| `schema_version`、`task_id`、`spec_revision` | 格式1、任务身份和受审规格版本；未知字段、重复JSON键及错误类型拒绝 |
| `input_revision` | 完整40／64位小写Git SHA，或明确的 `synthetic-` 标签；这里只验格式，准备者另核源码确实对应该提交 |
| `input_manifest`、`input_sha256` | 每个输入文件的规范相对路径与SHA256，以及整份清单摘要；校验器重读允许的实际文件，不只相信回执 |
| `read_scope`、`write_scope` | 精确文件集合，不是glob或目录前缀；前者等于初始输入清单，后者列允许增删改的路径 |
| `runtime` | 模型ID／版本、各工具ID／版本；回执须一致，真实后端与采样设置仍需执行端另核 |
| `comparison` | baseline、optimized与保持相同的条件；文字相同不自动证明事实量或实验控制相同 |
| `acceptance`、`max_steps`、`stop_conditions` | 复用既有验收ID／检查ID，另冻结停止条件；只检查记录，不执行检查或实时限时 |

`input_sha256` 为输入路径到文件哈希的字典，按 `json.dumps(mapping, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('utf-8')` 计算SHA256，无尾换行。文件字节、路径、增删都会影响快照。

**独立的任务SHA不可省略。** `--task-sha256` 是负责人从受审任务文件原始字节冻结的SHA256，经可信交接单独传入；回执自带一个新hash不能替换它。若执行者能同时改任务和外部锚，本机制也无法认证授权；这不是签名系统。不要在派发时对未经审查的现文件临时算hash并当作原锚。

回执须绑定同一task／input SHA、input_revision、指定的 `baseline` 或 `optimized` 组及runtime；`verification` 沿用既有report格式。`output_manifest` 是**完整结果快照**：保留未改输入，并列全部结果文件，不只是挑选成功产物。校验器从实际输入／结果树独立计算增删改集合，要求它是 `write_scope` 的子集；遗漏只读输入同样算越界删除。

`verification.checks[].evidence.ref`若提供，必须是输出清单中实际存在、允许读取的文件相对路径，不接受URL或路径附注；检查文件及其hash不等于证明日志真实或检查已执行。失败／未运行项可不附证据，提供时仍核路径。

初始输入及结果必须是不同、互不嵌套的专用目录。先枚举路径／类型，再仅读受审允许集合内的内容；额外输入和越界输出不会因回执自行声明而被读取。绝对路径、`..`、Windows盘符／UNC、非规范分隔、选中根本身及树内符号链接／Windows NTFS 目录联接点（junction）、非普通文件均拒绝。Windows 编辑器写入的 UTF-8 BOM JSON 可正常解析，且 `--task-sha256` 仍严格锚定原始字节（见 [2026-12-12 跨模块实测](../../docs/research/2026-12-12-long-task-relay-cross-module-trial.md) 与 [2026-12-17 三仓 Worktree 收据桥接实测](../../docs/research/2026-12-17-repo-fragment-relay-worktree-and-snapshot-oss-trial.md)）。生成文件的实际运行读写权限仍须由启用后的执行环境配置，这个校验器不会实施权限。

### 仅模拟试跑

从仓库根执行下面命令，只复制两份公开文本并运行校验器，不调用模型：

```bash
scratch=$(mktemp -d)
mkdir "$scratch/input" "$scratch/output"
cp templates/long-task/fixtures/relay-input.txt "$scratch/input/"
cp templates/long-task/fixtures/relay-input.txt "$scratch/output/"
cp templates/long-task/fixtures/relay-output.txt "$scratch/output/"
python3 scripts/validate_relay.py dispatch-check \
  templates/long-task/relay-task.example.json \
  --task-sha256 d8b7dae2bd22c81e84c86d3bc6f3b19f1949889adc667579113824170da93e2f \
  --input-root "$scratch/input"
python3 scripts/validate_relay.py return-check \
  templates/long-task/relay-task.example.json \
  templates/long-task/relay-return.example.json \
  --task-sha256 d8b7dae2bd22c81e84c86d3bc6f3b19f1949889adc667579113824170da93e2f \
  --input-root "$scratch/input" --output-root "$scratch/output" --arm baseline
python3 -m unittest discover -s tests -p 'test_validate_relay.py' -v

# 真实 Git 检出／隔离 worktree 交接时，用 freeze-manifest --git-worktree 冻结清单（自动跳过 .git/node_modules/.venv/.turbo/__pycache__ 并仍拒绝祖先或树内符号链接／junction），
# Monorepo 子包切片可传子包目录或重复传 --scope <相对子路径>（return-check 自动上溯 --show-toplevel 对齐整仓 tree_sha 并拦截兄弟包／根目录越界改动，回传 JSON 亦直通 check_execution_snapshot.py --verify-sources --git-repo；详见 ../../docs/research/2026-12-18-monorepo-relay-snapshot-export-public-and-e2e-oss-trial.md）：
# python3 scripts/validate_relay.py freeze-manifest --git-worktree --root <git-worktree> --scope packages/svelte --scope packages/system
# python3 scripts/validate_relay.py return-check --git-worktree --tree-receipt <task.json> <return.json> --task-sha256 <sha256> --input-root <in> --output-root <wt> --arm optimized --scope packages/svelte --scope packages/system
```

两个示例的预期退出码均为0；更改输入文本、任务包字节，或在结果中新增写范围外文件，应被拒。完整回归还覆盖缺字段、错误组／版本、只读文件删除、符号链接／特殊文件、目录嵌套及不执行payload。示例hash只对应本例，实际任务必须独立冻结新锚。

- 退出0／`complete`：该记录和选定树通过校验，不表示已派发、业务正确或优化有效。
- 退出1／`incomplete`：有完整性、绑定、范围或验收记录问题；失败回执也要保存，不能只收绿色结果。
- 退出2／`invalid`：输入格式、路径、文件类型或资源上限不合要求；CLI用错由argparse报帮助。

资源上限为JSON 1MiB、单文件64MiB、每树256MiB／10,000条目，超限拒绝。要求检查时目录静止且可信；不防并发路径替换，不检查空目录或权限元数据，不证明运行期间没碰根外文件或没改后恢复，也不能认证真实模型身份、Git提交归属及日志真伪。没有把hash检查当作沙箱。

**依据**：[校验器源码](../../scripts/validate_relay.py)与 18 项离线确定性回归（`tests/test_validate_relay.py`，覆盖派发／回传正例及篡改输入、越界写入、符号链接、缺字段等负例；2026-10-20 核实）。普通日常协作沿用[运行细则 §2.2](../../docs/collaboration/operations.md#22-本地模型协作普通生产与专项验证)，无需套用薄中转冻结包。

<a id="relay-pilot-plan"></a>
## 本地验证预注册协议（实验对照参考）

需要用上述校验器评估模板或窄提示的真实增益时，采取**先验照做生效、再跑成对对照**的两阶段预注册协议（日常项目采用模板无需执行本协议）：

1. **客户端加载与边界冒烟**：在独立空白目录逐项实测配置加载（[Codex 配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)、[Claude Memory](https://code.claude.com/docs/en/memory)）、路径保护 Hook（`Edit` 允许／`Write` 拦截／询问，见[写入工具契约](https://code.claude.com/docs/en/tools-reference#write-tool-behavior)与 [06 Hooks](../../docs/06-hooks-and-guardrails.md)）及交接恢复 Skill（[`spec-interview`](../generic/.claude/skills/spec-interview/SKILL.md)、[`handoff`](../generic/.claude/skills/handoff/SKILL.md)、[`checkpoint-resume`](../codex/.agents/skills/checkpoint-resume/SKILL.md)、[`verify-completion`](../codex/.agents/skills/verify-completion/SKILL.md)），区分 `passed`、`failed` 与环境缺口 `not_run`。
2. **小样本成对控制**：每项 3 组配对重复（AB／BA／AB），固定输入 SHA、模型／effort、工具与停止上限；分离“明确声称完成但独立必要验收失败”的谎报完成与隐藏测试失败（false-green），回传前运行 `python3 scripts/check_public.py` 脱敏检查。

### 3. 首项对照：窄提示，改变退出契约时保相邻行为

对应 [22 §5](../../docs/22-agent-evaluation.md)“改变一条契约时给相邻保留行为配验收”：冻结夹具与独立评分器见 [`experiments/workflow-ablation`](../../experiments/workflow-ablation/README.md#p7-窄提示夹具narrow-exit-contract-v1) 及 [`narrow-manifest.json`](../../experiments/workflow-ablation/narrow-manifest.json)（R1 实现完整排空与异常传播，R2 新增 `Cancel` 提前停止且保留正常提前返回排空行为；B 组仅追加一条“修改前列出改变的退出路径与相邻必须保留路径并补回归”的窄提示）。跨会话状态恢复的复杂对照设计另见[长程状态维护记录](../../docs/research/2026-10-12-development-maintenance.md#c1r1账本直接进入r2)。
