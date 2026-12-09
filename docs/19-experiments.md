# 19 · 实测记录

> 核实 2026-10-16（UTC+8）。**本页依据历史运行记录、确定性实测与公开数据复核，把实验转成可照做的选择与验证步骤。** 各实验的逐轮轨迹、审计修订与附加讨论见[研究记录](research/2026-10-12-experiment-records.md)。

<a id="复查状态2026-10-16-utc8"></a>

## 引用口径与证据边界

**引用任何实验数字时，同时保留实验类型、版本和成本口径。** E1–E3 的提示、精简轨迹、脚本及逐次汇总见[实验产物](../experiments/claude-e1-e3/README.md)，`/context` 分项见 [3.1](#31-补测用-context-分项2026-10-12)。全页共用以下边界：

- 公开记录支持主要汇总算术核对；模型运行未独立重现，E3 新增测试在旧代码失败的结果仅部分轨迹保留点名红测（见 §4）；
- E1–E3 运行于自带额外工具的云端容器，固定开销不代表本地或其他客户端；
- 美元与倍数均为历史客户端报告的 API 等价估算，不代替订阅消耗或实际账单；
- 确定性合成夹具与评估脚手架只验证脚本逻辑，不证明实机、真实引擎运行时或模型收益。

**依据**： E1–E3 产物与公开记录（见正文）；核实 2026-10-16。

## 1. 先看结论

**按任务取用下表建议，评估同时看正确性、过程和实际费用。**

| 建议 | 主要依据 | 最重要的局限 |
|---|---|---|
| 指令先写项目测试命令、回归要求与不能改的行为 | E3 的短文件组新增测试为 9/9，无文件组为 2/9；27 次均修好同一 bug | 文件长度和内容同时变化，不能单独归因于长短 |
| 小型只读任务先用单 Agent 基线 | E2 两组各三次均找到 29 处；拆分的历史 API 估算约 2 倍、墙钟约 2.7 倍 | 只测一个文件内的定位任务 |
| headless/CI 场景只开放必要工具 | E1 补测默认工具定义约 22.9k token，只留三工具约 2.5k | 云端工具集与版本影响开销 |
| 评估同时看正确性、过程和实际费用 | E3 全部成功仍有测试行为、轮数与用量差异 | API 等价估算不能代替订阅消耗或实际账单 |

任务级评估方法见 [22](22-agent-evaluation.md)。

**依据**： E1–E3 历史运行（见正文）；核实 2026-10-16。

## 2. 环境与方法

**固定基线提交，每次用干净目录与新会话隔离。**

| 项目 | 实验设置 |
|---|---|
| Agent 与模式 | Claude Code 2.1.294 headless：`claude -p --output-format json`（E1）或 `stream-json --verbose`（E2、E3） |
| 模型 | Haiku 5.5 为主；E1、E3 各加一组 Sonnet 5.5，E1 另测 Opus 5.5 |
| 实验仓库 | [hukkin/tomli](https://github.com/hukkin/tomli) `@43a86ad`（约 940 行纯 Python TOML 解析器，含完整 `unittest`） |
| 会话与目录隔离 | 每轮复制独立工作目录（建议使用中性临时目录名），传新 `--session-id` 与 `--no-session-persistence`，剥离父会话环境变量 |
| 权限放行 | 容器 root 下改用 `--allowedTools=Read,Edit,Write,Bash,Glob,Grep` 预放行 |

复现时避开四个命令行陷阱：`--tools=Read,Edit` 必须用等号连接（否则把 prompt 误解析为工具名）；无输入时重定向 `< /dev/null` 避免多等 3 秒；`tomli` 测试必须带 `PYTHONPATH=src python3 -m unittest`（直接 `discover -s tests` 会相对导入报错）。详见[固定环境、参数与隔离](research/2026-10-12-experiment-records.md#2-环境与方法)。

## 3. E1：固定开销

**先分解首轮输入组成，再裁剪工具或指令文件。** 空目录发送“只回复 OK”，统计 Anthropic 口径的总输入 `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`（注意：OpenAI Agents API 的 `input` 已含 cached、`output` 已含 reasoning，跨厂商统计时切勿重复相加，详见[厂商字段及原记录](research/2026-10-12-experiment-records.md#3-e1固定开销)）：

| 条件 | 单次请求输入 token | 关键观察 |
|---|---|---|
| 默认（Haiku 5.5） | **31,558** | 其中 26,709 为缓存读取；单次回复估算约 $0.0012 |
| 默认（Sonnet 5.5 / Opus 5.5） | 30,784 / 30,384 | 固定开销与模型档位基本无关（Opus 估算约 $0.052） |
| `--tools=Read,Edit,Bash` | **5,661** | 只保留 3 个核心工具，输入降幅超 80% |
| `--tools=`（关闭工具） | 2,939 | 仅剩系统提示约 2.2k 与约 0.7k 未分类开销 |
| `--disable-slash-commands` | 37,651 | 反常增加约 6k（3 次一致，原因未明） |
| `+ CLAUDE.md`（2KB / 20KB / 72KB） | 32,495 / 38,862 / 57,299 | 每 1KB 英文文本约增 350 token；缓存减费但不腾出上下文窗口 |

### 3.1 补测：用 `/context` 分项（2026-10-12）

在 Claude Code 2.1.296 同条件空目录运行零费用的 `claude -p "/context"`，并与同日一次真实 API 请求输入对照（[六组原表](research/2026-10-12-experiment-records.md#31-补测用-context-分项2026-10-12)）：

| 条件 | 系统提示 | 工具定义 | Skills 列表 | 指令文件 | `/context` 合计 | API 实际输入 |
|---|---|---|---|---|---|---|
| 默认 | 2.4k | **22.9k** | 2.4k | — | 27.7k | 33,213 |
| `--tools=Read,Edit,Bash` | 2.2k | **2.5k** | — | — | 4.7k | 5,761 |
| `--tools=` | 2.2k | — | — | — | 2.2k | 2,940 |
| `CLAUDE.md` 2KB / 20KB / 72KB | 2.4k | 22.9k | 2.4k | 765 / 7.1k / 25.6k | 28.5k / 34.9k / 53.3k | 34,145 / 40,517 / 58,958 |

工具 schema 约占默认请求 API 输入的 **69%**；`/context` 显示合计与 API 实际输入之间仍有 0.7k–5.7k 差额，只作同量级结构参考，不当成 2.1.294 的精确拆分。

## 4. E3：指令文件长短

**仓库指令文件优先写“猜不到的测试命令”与“修 bug 必补回归”两条硬约束。** 在 `tomli` 注入 `parse_hex_char` 的 off-by-one 缺陷（`"café"` 误解析为 `"café9"`），仅给用户症状提示，对比三种 `CLAUDE.md`（每种条件 Haiku 6 次 + Sonnet 3 次，共 27 轮）：

| 指标 | A：无 `CLAUDE.md` | B：短指令（2 条，约 250B） | C：`/init` 式长文档（526 行，约 30KB） |
|---|---|---|---|
| 修好 bug、测试全过 | 9/9 | 9/9 | 9/9 |
| 新增针对性测试（行为计数） | **2/9**（Haiku 2/6，Sonnet 0/3） | **9/9** | 8/9（Haiku 6/6，Sonnet 2/3） |
| 新增测试落点 | `test_misc.py` | `test_misc.py` | `tests/data/valid/*.toml` + `.json`（契合数据驱动风格） |
| 实际调用的测试命令 | 误跑 `pytest`（曾因缺包安装） | 项目 `PYTHONPATH=src` 命令 | 项目 `PYTHONPATH=src` 命令 |
| 平均输入 token（Haiku / Sonnet） | 161k / 56k | 163k / 54k | **309k / 162k** |
| 平均估算费用（Haiku / Sonnet） | $0.0066 / $0.047 | $0.0070 / $0.050 | **$0.0106 / $0.125** |
| 平均轮数 / 耗时中位数（秒） | 12.3 / 7.7 轮 · 27.6 / 22.7s | 12.5 / 7.3 轮 · 27.7 / 20.1s | 13.5 / 8.0 轮 · 35.0 / 31.8s |

**特有变量限制**：A/B/C 同时改变了文件长度与信息内容，不能单独归因于字数长短；原 `e3check.py` 还原源码后只看整套测试末行（坏基线本就有 14 个失败），经逐轮精简轨迹核对，19 轮新增用例均含真实转义断言，其中 4 轮在轨迹中保留了明确的点名红测记录。详见 [A/B/C 正文、成本与原记录](research/2026-10-12-experiment-records.md#4-e3指令文件长短)。

## 5. E2：子 Agent 的成本

**单文件只读定位任务直接由单 Agent 完成，不拆并行子代理。** 任务为找出 `src/tomli/` 全部 29 处 `TOMLDecodeError` 抛出位置（Haiku 5.5，每组 3 次）：

| 指标 | D：单 Agent 直接查 | S：并行两个子 Agent 分段查再汇总 |
|---|---|---|
| 找全 29 处准确率 | 3/3 | 3/3 |
| 平均累计输入 token（`modelUsage` 口径） | 61k | **108k**（约 1.8 倍） |
| 平均估算费用 | $0.0055 | **$0.0109**（约 2.0 倍） |
| 平均墙钟耗时 | 17.6 秒 | **47.1 秒**（约 2.7 倍，范围 30.8–70.2s） |

仅覆盖 grep 可直接定位的单文件任务，不否定跨模块独立调查或超大上下文隔离时的子代理价值。详见[提示、分组与明细](research/2026-10-12-experiment-records.md#5-e2子-agent-的成本)。

## 6. 如何在自己的仓库复现

**固定好／坏基线，一次只改所测因素，并验证新增测试在坏源码上因目标缺陷失败：**

```bash
claude -p --no-session-persistence --session-id "$(uuidgen)"   --output-format stream-json --verbose   --model claude-haiku-5-5   --tools=Read,Edit,Write,Bash,Glob,Grep   --allowedTools=Read,Edit,Write,Bash,Glob,Grep   "<只描述用户可见症状的提示词>" < /dev/null > run.jsonl

# 验证新增用例红绿：暂存修复源码 -> 定向跑新增测试确认失败 -> 恢复源码确认全绿
git stash push -- src && PYTHONPATH=src python3 -m unittest <新增测试模块> ; git stash pop
```

单配置不同轮次开销可相差 2 倍（如 E3 B 组 Haiku 为 $0.0055–$0.0120），三次先导只用于筛查明显退步。完整评估协议见[当前评估做法](22-agent-evaluation.md)与[历史命令](research/2026-10-12-experiment-records.md#6-如何在自己的仓库复现)。

## 7. E4：模板的确定性回归（2026-10-11 UTC+8）

**用合成坏输入持续检验脚本与校验器确实会拒绝异常状态。** E4 首轮建立引擎报告解析、长任务验收校验、配置脱敏导出、模板叠加与仓库链接检查共 5 套 53 个 `unittest` 方法；独立重放引擎报告子集时，旧脚本触发 43 条失败记录（42 个 `subTest` + 1 个方法级失败），修复版 6 方法（66 组夹具组合）全过。当前全仓已扩展为 24 阶段离线门禁（`python3 scripts/check_offline.py`）。详见[原报告与复演日志](research/2026-10-12-experiment-records.md#7-e4模板的确定性回归2026-10-11-utc8)。

### 一次 Skill 恢复行为探测（不是运行时兼容测试）

**恢复时先核最新 spec／日志、未完成 worker 与结果未知的外部动作。** 向独立会话直接提供两个恢复/验收 Skill 正文与故意不一致的合成状态（旧版绿灯、运行中 worker、超时的外部任务 J17），模型拒绝误报完成并逐项列出对账步骤、未重发未知副作用任务。详见[探测输入与输出](research/2026-10-12-experiment-records.md#一次-skill-恢复行为探测不是运行时兼容测试)。

## 8. E5：公开结果表的离线复核

**引用外部实验汇总前，先核对分母是“原始记录行数”还是“去重实验单元数”。** 对 Khatri 公开 `results_summary.csv`（固定提交 `084c4070`）做标准库算术复核，291 行对应 288 个 `(agent, strategy, task_id, repeat_index)` 单元（3 个单元各有两条重跑记录）：

| 条件 | 按原始全行统计（通过/行数） | 按单元取最新或最早记录（通过/单元数） |
|---|---|---|
| Claude（`none` / `always_on` / `selective`） | 25/47 · 25/46 · 25/45 | 24/45 · 25/45 · 25/45 |
| Codex（`none` / `always_on` / `selective`） | 30/51 · 29/51 · 27/51 | 30/51 · 29/51 · 27/51 |

后续核对作者公开数据库过滤脚本可对齐 288 单元正确性计数，但 CSV 本身不记录重试原因或成本分母。复核工具与 13 项单测见 [`experiments/context-results-audit`](../experiments/context-results-audit) 及[原表、去重与复算](research/2026-10-12-experiment-records.md#8-e5公开结果表的离线复核)。

## 9. 下一次 Codex 实验：先导，不预报收益

**现行对照见[强模型方法比较](../experiments/strong-short-task-20261117/README.md)；10 月[单变量先导和 workflow-ablation](research/2026-10-12-experiment-records.md#9-下一次-codex-实验先导不预报收益)保留隔离评估夹具设计。** Click 仅完成单次探索运行，不计入正式配对对照。

## 10. E6：路径 Hook 的确定性回归

**修改路径 Hook 时，双后端同步检验路径别名、异常退出码与合法 JSON 转义。** 基线 `445b8168` 曾暴露三类缺陷：

- `./` 与 `..` 词法别名漏匹配受保护路径；
- 非法 JSON 输入被退出码 `0` 静默放行；
- 拦截原因含控制字符时拼出非法输出 JSON。

修正后 `python3` 与 `jq` 双解析后端各通过同一组确定性回归（通用／Unity／Unreal 三份 `protect-paths.sh` 保持逐字节一致）：

```bash
python3 -m unittest discover -s tests -p test_protect_paths.py -v
TEST_PARSER=jq python3 -m unittest discover -s tests -p test_protect_paths.py -v
```

**局限**：返回状态 `1` 不等于宿主强制 `deny`，词法归一也不解析文件系统符号链接，编辑 Hook 不能替代操作系统权限或沙箱。

**依据**： [完整记录](research/2026-10-12-experiment-records.md#10-e6路径-hook-的确定性回归)；核实 2026-10-16。

## 11. 在自有仓库跑同题对照实验的防自欺脚本（冷热缓存分离 + 坏版必红校准）

**很多团队自测「加了某条 Skill 或换了某个新模型提速 30%」，复查却只是第二轮吃到了第一轮的磁盘编译缓存或 Prompt Cache，或者只跑了 3 题把随机波动当结论。** 在自有仓库复现配置对照实验时，用下述离线统计审计脚本同时强制核对「配对同题完成率」「冷／热缓存分拆成本」与「Wilson 置信区间重叠判定」：

```python
#!/usr/bin/env python3
"""离线审计两组 Agent 配置同题对照结果 JSONL，防止把缓存温差或小样本噪声误判为收益。"""
import json
import math
from pathlib import Path
import sys


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def summarize_arm(records: list[dict]) -> dict:
    n = len(records)
    passed = sum(1 for r in records if r.get("verified_pass") is True and r.get("known_bad_rejected") is True)
    cost = sum(float(r.get("cost_usd", 0.0)) for r in records)
    cache_read = sum(int(r.get("cache_read_tokens", 0)) for r in records)
    input_total = sum(int(r.get("input_tokens", 0)) + int(r.get("cache_read_tokens", 0)) for r in records)
    return {
        "tasks": n,
        "strict_passed": passed,
        "pass_rate_95ci": wilson_interval(passed, n),
        "total_cost_usd": round(cost, 4),
        "cache_hit_ratio": round(cache_read / input_total, 4) if input_total else 0.0,
    }


def compare_arms(baseline_jsonl: Path, candidate_jsonl: Path) -> dict:
    base = [json.loads(line) for line in baseline_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    cand = [json.loads(line) for line in candidate_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    base_ids = {r["task_id"] for r in base}
    cand_ids = {r["task_id"] for r in cand}
    if base_ids != cand_ids:
        raise ValueError(f"Unpaired task sets! Diff: {sorted(base_ids ^ cand_ids)}")

    b_sum, c_sum = summarize_arm(base), summarize_arm(cand)
    ci_overlap = not (c_sum["pass_rate_95ci"][0] > b_sum["pass_rate_95ci"][1] or b_sum["pass_rate_95ci"][0] > c_sum["pass_rate_95ci"][1])
    return {
        "baseline": b_sum,
        "candidate": c_sum,
        "confidence_intervals_overlap": ci_overlap,
        "verdict_hint": "NOISE_OR_INCONCLUSIVE (95% CI overlap)" if ci_overlap else "STATISTICALLY_SEPARATED",
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 audit_experiment_runs.py <baseline.jsonl> <candidate.jsonl>", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(compare_arms(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False, indent=2))
```

外部方法论参照可对比 [METR 2025 随机对照开发效率实验](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)与 [SWE-bench 官方评测隔离规范](https://www.swebench.com/)，所有实验原始 JSONL 与失败日志均须随同版本号固定归档。

## 来源

完整历史外部来源、固定版本及复核范围集中在[研究记录](research/2026-10-12-experiment-records.md#来源)；实验产物入口为 [claude-e1-e3](../experiments/claude-e1-e3/README.md)、[tests](../tests/) 和 [context-results-audit](../experiments/context-results-audit/)。
