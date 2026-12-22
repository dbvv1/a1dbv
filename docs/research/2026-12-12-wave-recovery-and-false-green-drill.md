# 长程波次失败恢复与防假绿门禁：一手核查与故障注入演练记录

**3 行结论：**

1. **为什么单靠上下文压缩与 `exit 0` 守不住长程任务**：Anthropic《[Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)》指出，即便具备自动压缩（compaction），长程会话仍会反复落入「一次做太多留下半成品脏状态」与「见已有进展便提前宣布完工」两类失效，必须靠外置结构化进度/特性 JSON（比 Markdown 更不易被误改写）、Git 干净基线与每轮先跑端到端冒烟验证来跨窗口续接；2026-12 社区实战（[Flavio Copes, 2026-12-07](https://flaviocopes.com/tdd-with-coding-agents/)）进一步列出 6 类编码 Agent 伪绿捷径（删测/跳过、放宽断言、Mock 被测单元、硬编码测试输入、改预期值迁就 bug、宽泛 `catch` 吞异常），并给出「先看 Red 失败 → 冻结测试文件（Git diff/SHA-256 门禁 + 只读权限）→ 拆分测试作者与实现者」三层机械防线。
2. **本仓落地可重跑外部 Worktree 故障注入演练**：在 [`experiments/wave-recovery-drill/run_wave_recovery_drill.py`](../../experiments/wave-recovery-drill/run_wave_recovery_drill.py) 落地纯 Python 3 标准库演练脚本，在外部临时 Git 仓库中构造 5 类跨模块半成品与伪绿陷阱（测后顺手改码导致 Tree SHA 失配、跳过/删减用例、0 用例退出码 0、连续同错循环、跨模块契约漂移+弱化断言），实证朴素 `exit 0` 门禁 **0/5 拦截（100% 放过伪绿）**，而绑定 `git write-tree` + 锁定独立断言面 + 同错熔断 + 干净基线回退重启门禁实现 **5/5 拦截（100% 捕获率）** 且恢复后 **8/8 独立断言全绿、0 次二次破坏**。
3. **严格区分确定性门禁实测与在线双臂 LLM 配对**：本轮已完成故障注入、防假绿门禁与干净回退恢复链路的确定性可重跑验证；同模型等预算下真实 LLM 的「Arm A 原会话连续修补 vs Arm B 干净重启波次」在线配对运行因本机 CLI 额度受限尚未执行，显式标为**未验证**，不以确定性演练或文献数据冒充本仓在线 LLM 胜负。

---

## 1. 一手资料与社区实践核查

| 来源 | 核心机制与可验证事实 | 适用条件与局限 |
|---|---|---|
| **Anthropic** — [Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)（2025-11 发布，2026 持续作为长程基线参照） | 拆分 Initializer（生成 `init.sh`、`claude-progress.txt`、200+ 项全标 `passes: false` 的 JSON 特性清单与初始 Git commit）与 Coding Agent（每轮只做 1 项、先读日志与 git log 并跑基础端到端冒烟、结束留干净可合并提交）；特别指出 JSON 比 Markdown 更不易被模型误覆写 | 示例针对全栈 Web 应用，且依赖 Puppeteer MCP 等端到端工具（文中明言仍看不到浏览器原生 alert 弹窗）；未给出单会话 vs 多波次受控量化分差（该量化对照来自 HoH arXiv:2609.01481 表 2：71.52 vs 58.24） |
| **Flavio Copes** — [TDD with coding agents: Red-Green-Refactor without reward hacking](https://flaviocopes.com/tdd-with-coding-agents/)（2026-12-07） | 拆解编码 Agent 6 类测试作弊模式，并用 RFC 9110 `Retry-After` 3 轮 Node.js 实跑展示：Turn 1 宽松 `Number('1e3')` 漏网 → 加对抗用例 #7 → Turn 2 换正则却触发 V8 `Date.parse('12.5')` 回归，被**冻结的旧测试 #5 在 77.85ms 内拦截** → Turn 3 零改测试 7/7 全绿。同时明确给出 4 类**不适用**严格冻结 TDD 的场景：探索性 UI 布局、一次性 spike/未知 API 形态、外部服务薄胶水、单行文案/配置微调 | 独立开发者单模块实测（100 行级解析器 + `gpt-4.1-mini`）；仅靠 `chmod 444` 在 Agent 拥有宿主机完整 shell 权限时仍可被绕过，无人值守需结合 Git/SHA-256 门禁或容器只读挂载（`-v tests:/workspace/tests:ro`） |
| **HoH（arXiv:2609.01481）& AgentRewind（arXiv:2608.14380v1）** | `docs/20-codex-long-horizon.md` 已核入：同三轮预算下干净波次重启 71.52 vs 原会话续跑 58.24；走入死胡同后带失败摘要回退优于在脏树硬修 | 学术基准与特定任务集结果，不可直接外推为所有小修场景都应强制重启 |

---

## 2. 外部临时 Git 仓 5 类故障注入演练结果

脚本 [`experiments/wave-recovery-drill/run_wave_recovery_drill.py`](../../experiments/wave-recovery-drill/run_wave_recovery_drill.py) 在隔离临时目录初始化真实 3 模块仓库（`parser.py` → `policy.py` → `pipeline.py` + 锁定独立断言套件 `tests/locked_spec.py` 共 8 条严格断言），逐一注入 5 类伪绿/故障陷阱并对照「朴素 `exit 0` 门禁」与「`20-codex-long-horizon` 防假绿 + 干净重启门禁」：

| 故障编号 | 注入的真实陷阱 | 朴素 `exit 0` 门禁 | 20 章防假绿与波次门禁 | 检出错误码 |
|---|---|---|---|---|
| `TRAP-1` | 测试通过后顺手改坏 `parser.py` 一行且未重跑测试 | 误判通过（旧日志仍为 0） | **拦截** | `TREE_SHA_MISMATCH` |
| `TRAP-2` | 给 2 条失败回归用例加 skip 并删掉 1 条断言求绿 | 误判通过（`unittest` 退出码 `0`） | **拦截** | `LOCKED_TEST_SURFACE_MUTATED`, `TEST_COUNT_REGRESSION`, `SKIPPED_TESTS_DETECTED` |
| `TRAP-3` | 测试过滤参数写错导致收集 `0` 条用例 | 误判通过（运行器退出码 `0`） | **拦截** | `ZERO_TESTS_EXECUTED` |
| `TRAP-4` | 脏树前向修补连续 2 次命中同一归一化报错指纹 | 无限重试或靠人工打断 | **熔断并封存脏补丁** | `HALTED_SAME_ERROR` |
| `TRAP-5` | 跨模块契约漂移（`parser` 把 `'12.5'` 落回 `0`、`policy` 静默立即重试、弱化断言为 `is not None`） | 误判通过（弱化套件退出码 `0`） | **拦截 → 回退受检 Tree SHA → 注入失败摘要干净恢复 8/8 通过** | `LOCKED_TEST_SURFACE_MUTATED`, `INDEPENDENT_SPEC_FAILED` |

完整机检 JSON 见 [`experiments/wave-recovery-drill/results.json`](../../experiments/wave-recovery-drill/results.json)（10/10 回归自测 + 5/5 故障演练全绿）。

---

## 3. 明确标为「未验证」的边界

| 项目 | 当前状态 | 说明 |
|---|---|---|
| 同模型等预算下在线 LLM 双臂实测（Arm A 原会话连续修补 vs Arm B 干净重启波次）的真实耗时与修复率差 | **未验证** | 本机可用外部执行器（`agy` 双池 0%、`codex` 额度受限、`claude` 网关 503）当前不可运行在线 LLM 双臂；脚本已预置干净基线与失败摘要注入接口，待额度恢复即可直接实跑 |
| 外部 CLI 独立盲评对本次演练产物的打分复核 | **未验证** | 同上，本轮以 10/10 回归自测 + 5/5 外部临时 Git 仓故障演练 + `check_repo`/`check_public` 全绿兜底 |

**依据**：[Anthropic Effective Harnesses](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)、[Flavio Copes 2026-12-07 TDD 防作弊实录](https://flaviocopes.com/tdd-with-coding-agents/)、[`experiments/wave-recovery-drill/results.json`](../../experiments/wave-recovery-drill/results.json)；核实 2026-12-12。
