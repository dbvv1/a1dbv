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

# 验证新增用例红绿：零暂存污染检出未修复 HEAD 基线 -> 拷入新增测试确认必红 -> 回到当前工作树确认全绿
(
  set -euo pipefail
  new_test="<新增测试模块>"
  top="$(git rev-parse --show-toplevel)"
  PY_BIN=""
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys" >/dev/null 2>&1; then
      PY_BIN="$c"; break
    fi
  done
  [ -n "$PY_BIN" ] || { echo "拒绝：未找到可用 Python 3 解释器。" >&2; exit 2; }
  py_sep="$("$PY_BIN" -c 'import os; print(os.pathsep)' | tr -d '\r\n')"
  to_py_path() { command -v cygpath >/dev/null 2>&1 && [ "$py_sep" = ";" ] && cygpath -m "$1" || printf '%s' "$1"; }
  top_py="$(to_py_path "$top")"
  bad_wt="$(to_py_path "$(mktemp -d)")"
  trap 'git -C "$top" worktree remove --force "$bad_wt" >/dev/null 2>&1 || rm -rf "$bad_wt"' EXIT
  git -C "$top" -c core.autocrlf=false worktree add -q --detach "$bad_wt" HEAD
  test_rel="${new_test%.py}"
  [[ "$new_test" == *.py || -f "$top/$new_test" ]] && test_rel="$new_test" || test_rel="${test_rel//./\/}.py"
  mkdir -p "$bad_wt/$(dirname "$test_rel")"
  cp "$top/$test_rel" "$bad_wt/$test_rel"
  bad_py="$bad_wt${PYTHONPATH:+${py_sep}$PYTHONPATH}"; [ -d "$bad_wt/src" ] && bad_py="$bad_wt/src${py_sep}$bad_py"
  set +e
  bad_out="$(cd "$bad_wt" && PYTHONPATH="$bad_py" "$PY_BIN" -m unittest "$new_test" 2>&1)"
  bad_rc=$?
  set -e
  printf '%s\n' "$bad_out"
  if [ "$bad_rc" -eq 0 ]; then
    echo "拒绝：未修复基线 HEAD 意外通过（rc=0），新增测试未能检出目标缺陷。" >&2; exit 1
  elif [ "$bad_rc" -eq 126 ] || [ "$bad_rc" -eq 127 ] || [ "$bad_rc" -eq 49 ] || [ "$bad_rc" -eq 9009 ]; then
    echo "拒绝：未修复基线测试解释器未能启动（rc=$bad_rc）。" >&2; exit 2
  elif printf '%s\n' "$bad_out" | grep -Eq 'unittest\.loader\._FailedTest|Failed to import test module|\b(ImportError|ModuleNotFoundError|SyntaxError|IndentationError):|\bRan 0 tests\b'; then
    echo "拒绝：未修复基线因导入／语法错误或 0 用例终止，未进入目标行为断言。" >&2; exit 2
  fi
  cur_py="$top_py${PYTHONPATH:+${py_sep}$PYTHONPATH}"; [ -d "$top/src" ] && cur_py="$top_py/src${py_sep}$cur_py"
  cur_out="$(cd "$top" && PYTHONPATH="$cur_py" "$PY_BIN" -m unittest "$new_test" 2>&1)"
  printf '%s\n' "$cur_out"
  if printf '%s\n' "$cur_out" | grep -Eq '\bRan 0 tests\b|\bskipped=[1-9]'; then
    echo "拒绝：当前工作树新增测试 0 用例或含跳过项，不算有效转绿。" >&2; exit 2
  fi
)
```

单配置不同轮次开销可相差 2 倍（如 E3 B 组 Haiku 为 $0.0055–$0.0120），三次先导只用于筛查明显退步；勿用 `git stash push -- src ... ; git stash pop` 验红绿，且基线必红须排除导入或语法崩溃，详见[无损红绿与预检实测](research/2026-12-18-pr-preflight-shallow-boundary-setext-and-worktree-redgreen-oss-trial.md)与[红绿导入守卫及配对桥接五仓实测](research/2026-12-19-control-plane-link-parity-plan-contract-hook-containment-and-eval-bridge-oss-trial.md)。完整评估协议见[当前评估做法](22-agent-evaluation.md)与[历史命令](research/2026-10-12-experiment-records.md#6-如何在自己的仓库复现)。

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

**很多团队自测「加了某条 Skill 或换了某个新模型提速 30%」，复查却只是第二轮吃到了第一轮的磁盘编译缓存或 Prompt Cache，或者只跑了 3 题把随机波动当结论。** 在自有仓库复现配置对照实验时，用下述离线统计审计脚本同时强制核对「配对同题唯一性」「冷／热缓存命中差告警」「`known_bad_rejected` 坏版必红分项」「配对分歧对精确 McNemar 检验」与「Wilson 95% 置信区间」：

```python
#!/usr/bin/env python3
"""离线审计两组 Agent 配置同题对照结果 JSONL，拦截重复题、跨客户端缓存温差混杂、零测/跳测假通过与坏版假绿。"""
import argparse
import json

def _strict_json_loads(raw):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)
import math
import os
from pathlib import Path
import re
import sys
import tempfile

RUN_SUFFIX_RE = re.compile(r"^(.+)#run\d+$")


def _is_link_or_junction(path: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return path.is_symlink() or bool(is_junc and is_junc(path))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _check_nonsymlink(raw: Path, label: str) -> Path:
    abs_p = Path(os.path.abspath(str(raw)))
    for cand in (abs_p, abs_p.resolve(strict=False)):
        for anc in (cand, *cand.parents):
            if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
                continue
            if _is_link_or_junction(anc):
                raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
    return abs_p.resolve()


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def mcnemar_exact_p(base_only: int, cand_only: int) -> float:
    k = base_only + cand_only
    if k == 0:
        return 1.0
    m = min(base_only, cand_only)
    tail = sum(math.comb(k, i) for i in range(m + 1)) / (2 ** k)
    return round(min(1.0, 2.0 * tail), 6)


def load_arm(path: Path) -> list[dict]:
    checked = _check_nonsymlink(path, "arm_jsonl")
    if not checked.is_file():
        raise ValueError(f"File not found: {path}")
    records: list[dict] = []
    seen: set[str] = set()
    dups: list[str] = []
    for lineno, raw in enumerate(checked.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            row = _strict_json_loads(raw)
        except ValueError as exc:
            raise ValueError(f"{checked.name}:{lineno} invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{checked.name}:{lineno} expected JSON object")
        tid = row.get("task_id")
        if not isinstance(tid, str) or not tid.strip():
            raise ValueError(f"{checked.name}:{lineno} missing non-empty string 'task_id'")
        if tid in seen:
            dups.append(tid)
        seen.add(tid)
        records.append(row)
    if not records:
        raise ValueError(f"{checked.name} has 0 records")
    if dups:
        raise ValueError(f"{checked.name} contains duplicate task_id(s): {sorted(set(dups))}")
    return records


def _non_neg_int(val: object, field: str) -> int:
    if val is None:
        return 0
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"Field '{field}' must be a non-negative integer, got {val!r}")
    return val


def _is_fake_test_pass(row: dict, forbid_skipped: bool) -> bool:
    t_ran = row.get("tests_ran")
    t_skip = row.get("tests_skipped")
    if t_ran is not None:
        _non_neg_int(t_ran, "tests_ran")
    if t_skip is not None:
        _non_neg_int(t_skip, "tests_skipped")
    if row.get("verified_pass") is not True:
        return False
    if t_ran is not None and int(t_ran) == 0:
        return True
    if forbid_skipped and t_skip is not None and int(t_skip) > 0:
        return True
    return False


def _extract_cache_tokens(row: dict, cache_accounting: str) -> tuple[int, int]:
    raw_in = row.get("input_tokens") if row.get("input_tokens") is not None else row.get("promptTokenCount")
    in_tok = _non_neg_int(raw_in, "input_tokens")
    cw_tok = _non_neg_int(
        row.get("cache_write_tokens", row.get("cache_creation_tokens", row.get("cache_creation_input_tokens"))),
        "cache_write_tokens",
    )
    excl_cands = [
        _non_neg_int(row.get(k), k)
        for k in ("cache_read_tokens", "cache_read_input_tokens")
        if row.get(k) is not None
    ]
    incl_cands = [
        _non_neg_int(row.get(k), k)
        for k in ("cached_input_tokens", "cachedContentTokenCount")
        if row.get(k) is not None
    ]
    max_excl = max(excl_cands, default=0)
    max_incl = max(incl_cands, default=0)
    if max_incl > 0 and max_excl == 0:
        cr_tok, native_inclusive = max_incl, True
    elif max_excl > 0:
        cr_tok, native_inclusive = max_excl, False
    elif incl_cands and not excl_cands:
        cr_tok, native_inclusive = max_incl, True
    else:
        cr_tok, native_inclusive = 0, False
    inc_flag = row.get("input_includes_cache")
    if inc_flag is not None and not isinstance(inc_flag, bool):
        raise ValueError(f"Field 'input_includes_cache' must be boolean, got {inc_flag!r}")
    is_inclusive = inc_flag if isinstance(inc_flag, bool) else (native_inclusive or cache_accounting == "inclusive")
    if is_inclusive:
        if cr_tok > in_tok:
            raise ValueError(f"Task '{row.get('task_id')}': cached tokens ({cr_tok}) exceed inclusive input_tokens ({in_tok})")
        return cr_tok, in_tok + cw_tok
    return cr_tok, in_tok + cw_tok + cr_tok


def _base_task_id(row: dict) -> str:
    explicit = row.get("base_task_id")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    tid = str(row["task_id"]).strip()
    m = RUN_SUFFIX_RE.match(tid)
    return m.group(1) if m else tid


def _group_task_outcomes(records: list[dict], forbid_skipped: bool = False) -> dict[str, bool]:
    grouped: dict[str, list[bool]] = {}
    for r in records:
        btid = _base_task_id(r)
        eff_ver = (r.get("verified_pass") is True) and not _is_fake_test_pass(r, forbid_skipped)
        strict_ok = eff_ver and (r.get("known_bad_rejected") is True)
        grouped.setdefault(btid, []).append(strict_ok)
    return {btid: all(runs) for btid, runs in grouped.items()}


def summarize_arm(records: list[dict], cache_accounting: str = "exclusive", forbid_skipped: bool = False) -> dict:
    n = len(records)
    fake_passes = sum(1 for r in records if _is_fake_test_pass(r, forbid_skipped))
    verified = sum(1 for r in records if (r.get("verified_pass") is True and not _is_fake_test_pass(r, forbid_skipped)))
    known_bad_failed = sum(1 for r in records if r.get("known_bad_rejected") is not True)
    passed = sum(
        1 for r in records
        if (r.get("verified_pass") is True and not _is_fake_test_pass(r, forbid_skipped) and r.get("known_bad_rejected") is True)
    )
    task_outcomes = _group_task_outcomes(records, forbid_skipped=forbid_skipped)
    distinct_n = len(task_outcomes)
    distinct_passed = sum(1 for ok in task_outcomes.values() if ok)
    unknown_cost = 0
    cost_sum = 0.0
    cache_read = 0
    input_total = 0
    for r in records:
        raw_cost = r.get("cost_usd", 0.0)
        if raw_cost is None:
            unknown_cost += 1
        else:
            if isinstance(raw_cost, bool) or not isinstance(raw_cost, (int, float)) or not math.isfinite(raw_cost) or raw_cost < 0:
                raise ValueError(f"Field 'cost_usd' must be a non-negative finite number or null, got {raw_cost!r}")
            cost_sum += float(raw_cost)
        cr_tok, row_denom = _extract_cache_tokens(r, cache_accounting)
        cache_read += cr_tok
        input_total += row_denom
    return {
        "tasks": n,
        "distinct_tasks": distinct_n,
        "verified_passed": verified,
        "fake_test_pass_rows": fake_passes,
        "known_bad_failed": known_bad_failed,
        "strict_passed": passed,
        "distinct_pass_pow_k": distinct_passed,
        "pass_rate_95ci": wilson_interval(distinct_passed, distinct_n),
        "unknown_cost_tasks": unknown_cost,
        "total_cost_usd": None if unknown_cost > 0 else round(cost_sum, 4),
        "cache_hit_ratio": round(cache_read / input_total, 4) if input_total else 0.0,
    }


def compare_arms(baseline_jsonl: Path, candidate_jsonl: Path, max_cache_gap: float = 0.20,
                 cache_accounting: str = "exclusive", forbid_skipped: bool = False) -> dict:
    base = load_arm(baseline_jsonl)
    cand = load_arm(candidate_jsonl)
    base_map = {r["task_id"]: r for r in base}
    cand_map = {r["task_id"]: r for r in cand}
    if base_map.keys() != cand_map.keys():
        raise ValueError(f"Unpaired task sets! Diff: {sorted(base_map.keys() ^ cand_map.keys())}")

    b_sum = summarize_arm(base, cache_accounting=cache_accounting, forbid_skipped=forbid_skipped)
    c_sum = summarize_arm(cand, cache_accounting=cache_accounting, forbid_skipped=forbid_skipped)
    b_tasks = _group_task_outcomes(base, forbid_skipped=forbid_skipped)
    c_tasks = _group_task_outcomes(cand, forbid_skipped=forbid_skipped)
    if b_tasks.keys() != c_tasks.keys():
        raise ValueError(f"Unpaired base_task_id sets! Diff: {sorted(b_tasks.keys() ^ c_tasks.keys())}")
    b_run_counts: dict[str, int] = {}
    c_run_counts: dict[str, int] = {}
    for r in base:
        bt = _base_task_id(r)
        b_run_counts[bt] = b_run_counts.get(bt, 0) + 1
    for r in cand:
        bt = _base_task_id(r)
        c_run_counts[bt] = c_run_counts.get(bt, 0) + 1
    mismatched_k = [bt for bt in sorted(b_tasks) if b_run_counts.get(bt) != c_run_counts.get(bt)]
    if mismatched_k:
        raise ValueError(f"Unpaired Pass^k run counts per base_task_id: {mismatched_k}")

    both_pass = both_fail = base_only = cand_only = 0
    for btid in b_tasks:
        b_ok = b_tasks[btid]
        c_ok = c_tasks[btid]
        if b_ok and c_ok:
            both_pass += 1
        elif b_ok and not c_ok:
            base_only += 1
        elif c_ok and not b_ok:
            cand_only += 1
        else:
            both_fail += 1

    cache_gap = round(abs(c_sum["cache_hit_ratio"] - b_sum["cache_hit_ratio"]), 4)
    warnings: list[str] = []
    if cache_gap > max_cache_gap:
        warnings.append(
            f"CACHE_CONFOUNDING: cache_hit_ratio gap {cache_gap:.4f} > {max_cache_gap:.4f} "
            f"(baseline={b_sum['cache_hit_ratio']}, candidate={c_sum['cache_hit_ratio']})"
        )
    if b_sum["known_bad_failed"] > 0 or c_sum["known_bad_failed"] > 0:
        warnings.append(
            f"KNOWN_BAD_CALIBRATION_FAILED: baseline={b_sum['known_bad_failed']}, "
            f"candidate={c_sum['known_bad_failed']}"
        )
    if b_sum["fake_test_pass_rows"] > 0 or c_sum["fake_test_pass_rows"] > 0:
        warnings.append(
            f"ZERO_TESTS_OR_SKIPPED_FAKE_PASS: baseline={b_sum['fake_test_pass_rows']}, "
            f"candidate={c_sum['fake_test_pass_rows']}"
        )

    ci_overlap = not (c_sum["pass_rate_95ci"][0] > b_sum["pass_rate_95ci"][1] or b_sum["pass_rate_95ci"][0] > c_sum["pass_rate_95ci"][1])
    p_val = mcnemar_exact_p(base_only, cand_only)
    if warnings:
        hint = "CONFOUNDED_OR_INVALID_CALIBRATION"
    elif (not ci_overlap or p_val < 0.05) and cand_only > base_only:
        hint = "STATISTICALLY_SEPARATED_CANDIDATE_BETTER"
    elif (not ci_overlap or p_val < 0.05) and base_only > cand_only:
        hint = "STATISTICALLY_SEPARATED_BASELINE_BETTER"
    else:
        hint = "NOISE_OR_INCONCLUSIVE (McNemar p>=0.05 and 95% CI overlap)"

    return {
        "baseline": b_sum,
        "candidate": c_sum,
        "paired_discordant": {
            "both_pass": both_pass,
            "both_fail": both_fail,
            "base_only_pass": base_only,
            "cand_only_pass": cand_only,
        },
        "mcnemar_exact_p": p_val,
        "cache_hit_gap": cache_gap,
        "confidence_intervals_overlap": ci_overlap,
        "confound_warnings": warnings,
        "verdict_hint": hint,
    }


def _run_selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="ab_audit_st_") as td:
        root = Path(td).resolve()
        a = root / "a.jsonl"
        b = root / "b.jsonl"
        c = root / "c_zero.jsonl"
        a.write_text(json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": True, "tests_ran": 4, "input_tokens": 2000, "cache_read_tokens": 8000, "cost_usd": 0.02}) + "\n", encoding="utf-8")
        b.write_text(json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": True, "tests_ran": 4, "input_tokens": 10000, "cached_input_tokens": 8000, "cost_usd": 0.02}) + "\n", encoding="utf-8")
        c.write_text(json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": True, "tests_ran": 0, "input_tokens": 2000, "cache_read_tokens": 8000, "cost_usd": 0.02}) + "\n", encoding="utf-8")
        rep_ok = compare_arms(a, b)
        if rep_ok["cache_hit_gap"] != 0.0 or rep_ok["confound_warnings"]:
            raise RuntimeError(f"cross-client cache normalization failed: {rep_ok}")
        rep_zero = compare_arms(a, c)
        if rep_zero["candidate"]["strict_passed"] != 0 or not rep_zero["confound_warnings"]:
            raise RuntimeError(f"zero-test fake pass not caught: {rep_zero}")
        d_hyb = root / "d_hyb.jsonl"
        d_hyb.write_text(json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": True, "tests_ran": 4, "input_tokens": 10000, "cache_read_tokens": 0, "cached_input_tokens": 8000, "cost_usd": 0.02}) + "\n", encoding="utf-8")
        if compare_arms(a, d_hyb)["cache_hit_gap"] != 0.0:
            raise RuntimeError("hybrid default-0 cache_read_tokens shadowed cached_input_tokens")
    print(json.dumps({"selftest": "passed"}))
    return 0


def main(argv: list[str] | None = None) -> int:
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Audit paired A/B experiment JSONL runs.")
    parser.add_argument("baseline_jsonl", nargs="?", type=Path, help="Baseline arm JSONL")
    parser.add_argument("candidate_jsonl", nargs="?", type=Path, help="Candidate arm JSONL")
    parser.add_argument("--max-cache-gap", type=float, default=0.20, help="Max allowed cache_hit_ratio gap (0..1)")
    parser.add_argument("--cache-accounting", choices=("exclusive", "inclusive"), default="exclusive",
                        help="Default input_tokens cache accounting when row omits native inclusive fields")
    parser.add_argument("--forbid-skipped", action="store_true", help="Treat tests_skipped > 0 as a fake pass confound")
    parser.add_argument("--fail-on-confound", action="store_true", help="Exit 1 if confound_warnings is non-empty")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional output JSON report path")
    parser.add_argument("--selftest", action="store_true", help="Run deterministic offline self-tests")
    args = parser.parse_args(argv)
    if args.selftest:
        return _run_selftest()
    if args.baseline_jsonl is None or args.candidate_jsonl is None:
        print("Error: baseline_jsonl and candidate_jsonl are required unless --selftest is passed", file=sys.stderr)
        return 2
    if not (0.0 <= args.max_cache_gap <= 1.0):
        print("Error: --max-cache-gap must be between 0.0 and 1.0", file=sys.stderr)
        return 2
    try:
        report = compare_arms(
            args.baseline_jsonl, args.candidate_jsonl,
            max_cache_gap=args.max_cache_gap, cache_accounting=args.cache_accounting,
            forbid_skipped=args.forbid_skipped,
        )
        if args.json_out is not None:
            out_p = _check_nonsymlink(args.json_out, "--json-out")
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if (args.fail_on_confound and report["confound_warnings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
```

**适用边界**：
- **何时适用**：自有仓库两臂配对同题对照。可直连 [22 · 离线同题 A/B 评测](22-agent-evaluation.md) `--export-jsonl-dir`，按 `base_task_id` 聚合 `Pass^k`，归一 Anthropic `cache_read_tokens`、OpenAI/Codex `cached_input_tokens` 与 Gemini `cachedContentTokenCount`，并阻断 `tests_ran=0`／`--forbid-skipped` 跳测假绿。
- **何时不适用**：只校验离线日志配对与统计混杂，不替代采集阶段的交错执行与题面隔离，也不覆盖跨模型在线延迟分布。实测见 [2026-12-12 实验审计实测](research/2026-12-12-experiment-runs-audit-trial.md)、[跨仓切片与配对审计](research/2026-12-18-minimal-bash-loop-slice-worktree-pr-preflight-and-rework-ab-oss-trial.md) 与 [多端缓存与 Pass^k 配对实测](research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)。

外部方法论参照可对比 [METR 2025 随机对照开发效率实验](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)与 [SWE-bench 官方评测隔离规范](https://www.swebench.com/)，所有实验原始 JSONL 与失败日志均须随同版本号固定归档。

## 12. Prompt Caching 前缀稳定性与跨厂商成本离线审计（2026-12）

- **离线工具**：[`experiments/prompt-cache-cost-audit/audit_prompt_cache.py`](../experiments/prompt-cache-cost-audit/README.md)（纯 Python 3 标准库，含 32 项无 `assert` 自测）。
- **验证内容**：(a) 扫描 Anthropic / OpenAI（含 GPT-6.2 Responses 与 Codex `exec --json`） / Gemini（展开 `tools[*].functionDeclarations` 与 `thinkingConfig`）请求流、Claude Code `stream-json`/项目会话 JSONL、OTel `{spans:[...]}` 及 [22 · A/B 导出臂](22-agent-evaluation.md) 中的前缀失效反模式与 `OBSERVED_ZERO_CACHE_READ` 遥测零读取；(b) 复算 8 个跨厂商配置在 `2 / 10 / 50` 轮与 4 档命中率下的成本倍数与回本轮次。详见 [`results.json`](../experiments/prompt-cache-cost-audit/results.json)、[缓存核查](research/2026-12-12-prompt-caching-prefix-stability-and-cost-math.md) 与 [五仓与真实轨迹实测](research/2026-12-18-monorepo-readiness-harness-cache-and-trace-oss-trial.md)。
- **未验证边界**：离线结构/遥测核验与公开牌价算术（**他仓采用 = 0**，独立盲评**未评**）；云端真实账单实扣、跨机路由驱逐与订阅扣额标**未验证**。

## 13. 原生 Windows 跨模块验证指引实测与外部开源仓边界检验（2026-12）

- **实测范围**：围绕 [docs/decisions/verification.md](decisions/verification.md) 在原生 Windows（Python 3.13.5）复跑 7 组本仓跨模块套件（`check_repo`+模板、`validate_relay`、`prepare_git_delivery`、`check_public`、`check_offline`、`context-results-audit`、`recovery-outcome`）与 2 组独立外部开源仓（MIT `bottlepy/bottle@4bf4816`、BSD-3 `Python-Markdown/markdown@748c156`），提炼 7 条跨 OS 规则及“何时不必重检出”反例写回读者入口（详见 [2026-12-12 跨模块验证对照](research/2026-12-12-p1-cross-module-verification-guidance-trial.md)）。
- **证据分层与未验证边界**：7 组本仓套件属**样板自测**，2 组上游仓属**外部公开仓库边界实测**，**他仓采用 = 0**；**独立第三方盲评未评（`UNREVIEWED`）**，POSIX 原语分支（`os.mkfifo`/`os.killpg`/`os.getpgrp`）在 Windows 显式跳过，跨模型互不泄题双臂实验未执行。

## 来源

完整历史外部来源、固定版本及复核范围集中在[研究记录](research/2026-10-12-experiment-records.md#来源)与 [2026-12-12 缓存核查](research/2026-12-12-prompt-caching-prefix-stability-and-cost-math.md)；实验产物入口为 [claude-e1-e3](../experiments/claude-e1-e3/README.md)、[tests](../tests/)、[context-results-audit](../experiments/context-results-audit/) 与 [prompt-cache-cost-audit](../experiments/prompt-cache-cost-audit/README.md)。
