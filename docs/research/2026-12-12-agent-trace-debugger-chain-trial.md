# 跨模块真实任务试跑：OTel GenAI 追踪调试门禁（`docs/17` + `docs/22` → `agent-trace-debugger-gate`）

> **结论（先看这里）**：直接把本仓已有 16 条公开 SWE-bench JSONL 真实轨迹喂给修改前的 `analyze_agent_trace.py` 时，**9 条已解决轨迹 100% 误报（`9/9`）且 2 条 184x/29x 失控循环轨迹 0% 检出（`0/2`）**，全量 10 项验证仅过 `3/10`（`2.597s`）。修复扁平步骤 JSONL 识别、状态恢复口径与 CLI fail-closed 后，10 项验证升至 **`10/10`**（`2.787s` / `python -O` `2.537s`），9 条已解决轨迹降至 **`0/9` 误报**、2 条失控循环 **`2/2` 检出**并成功导出可复现最小夹具、另检出 1 条测试失败后仍提交的真实 `SWALLOWED_ERROR_FAKE_GREEN`（`django-14034`）；但其余 **4/7 条语义逻辑出错的未解决轨迹结构干净，无法靠离线轨迹规则发现**——离线追踪调试只能作为结构防呆层，不能替代独立测试集。

> 核实日期：2026-12-12 · 证据层级：本仓离线真实公开轨迹回放 + OTel/CLI 边界自测；**外部仓库采用：`0`**；**独立盲审：未评（`UNREVIEWED`）**；真实生产 OTLP Collector 与在线 LLM 归因标为 **「未验证」**。

## 1. 读者入口与真实任务设计

- **跨模块读者路径**：[`docs/17-troubleshooting.md#214`](../17-troubleshooting.md)（排障入口）+ [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md)（评估夹具沉淀）→ [`experiments/agent-trace-debugger-gate/analyze_agent_trace.py`](../../experiments/agent-trace-debugger-gate/analyze_agent_trace.py)。
- **任务 1（真实公开轨迹回放）**：直接回放本仓 [`experiments/agent-budget-circuit-breaker/public_traces/`](../../experiments/agent-budget-circuit-breaker/public_traces/manifest.json) 已收录的 **16 条 MIT 许可真实 SWE-bench Verified JSONL 轨迹**（来源 `tarsur385/swebench-verified-trajectories`，涵盖 Claude Opus 4.6、Claude 4.5 Haiku、GLM-5；其中 9 条 `resolved=true`、7 条 `resolved=false`），检验误报率、`TOOL_LOOP` 召回率与 `--export-fixture` 往返复现。
- **任务 2（第二任务边界验证）**：验证 OTel GenAI 恢复型错误、扁平步骤 JSONL 未恢复/已恢复测试失败、缺失文件、畸形 JSONL、非法 `--loop-threshold 1` 与内置 `--selftest`（常规与 `python -O` 双模式）。

## 2. 修改前后实测对照

| 验证项 | 修改前（Before，`2.597s`） | 修改后（After，`2.787s` / `-O` `2.537s`） | 根因与改法 |
|---|---|---|---|
| 01. 9 条已解决真实 SWE-bench 轨迹零误报 | **FAIL**（`9/9` 全误报 `SWALLOWED_ERROR_FAKE_GREEN`） | **PASS**（`0/9` 误报） | 旧版忽略 `tool_name`，把每步落成唯一 `span_i`，导致中间重试成功无法抵消前序错误 |
| 02. 2 条失控循环轨迹检出 `TOOL_LOOP` | **FAIL**（`0/2`，184x 与 29x 循环均漏检） | **PASS**（`2/2`，`astropy-14995` 与 `django-15525` 全检出） | 旧版仅认 `gen_ai.tool.name`，导致扁平 JSONL 的 `tool_events=[]`；补齐 `tool_name` + `action_hash` 识别 |
| 03. 真实循环轨迹最小夹具导出并往返复现 | **FAIL**（`232/250`，回放仅报 `SWALLOWED_ERROR_FAKE_GREEN`） | **PASS**（`207/250`，回放稳定复现 `TOOL_LOOP`） | 扁平轨迹正确提取因果 `step_*` 与 `TOOL_LOOP` 后往返一致 |
| 04. OTel 恢复型错误零误报 | PASS（`rc=0`） | PASS（`rc=0`） | 保留 OTel `invoke_agent` / `execute_tool` 既有语义不变 |
| 05. 扁平 JSONL 未恢复测试失败拦截 | PASS（`rc=1`） | PASS（`rc=1`，同步命中真实 `django-14034`） | 对 `is_test=true` 单独跟踪 `flat:test` 恢复状态 |
| 06. 扁平 JSONL 已恢复测试失败放行 | **FAIL**（`rc=1` 误报） | **PASS**（`rc=0`） | 同类 `flat:test` 后续 `exit_code=0` 正确标记已恢复 |
| 07. 缺失 `--trace` 文件 fail-closed | **FAIL**（抛出 `FileNotFoundError` traceback） | **PASS**（`rc=1`，输出合法 `INVALID_TRACE` JSON） | CLI 捕获 `OSError`/`ValueError`/`JSONDecodeError` 统一 fail-closed |
| 08. 畸形 JSONL fail-closed | **FAIL**（抛出 `ValueError` traceback） | **PASS**（`rc=1`，输出合法 `INVALID_TRACE` JSON） | 同上，无裸 traceback |
| 09. 非法 `--loop-threshold 1` 拦截 | **FAIL**（误判正常轨迹为 `FAIL_DETECTED`） | **PASS**（`rc=1`，`INVALID_TRACE`） | 拒绝 `bool` 与 `< 2` 的阈值 |
| 10. 内置 `--selftest`（含 `python -O`） | PASS（`14/14`） | PASS（`20/20`，常规与 `-O` 均通过） | 按 `AGENTS.md:L55` 补齐 6 项回归用例（零 `assert`） |

## 3. 16 条真实 SWE-bench 轨迹分项结果与适用边界

- **9 条 `resolved=true` 轨迹**：修改后 **9/9 全部 `PASS`（0 误报）**。
- **7 条 `resolved=false` 轨迹**：
  - **3/7 检出结构性静默/失控故障（Precision `3/3 = 100%`，结构 Recall `3/7 = 42.9%`）**：
    1. `glm-5-high__astropy__astropy-14995.jsonl`（250 步、`LimitsExceeded`、末步 `exit_code=127`）：检出 `TOOL_LOOP`（含 184 次连续重复 `bash`）。
    2. `glm-5-high__django__django-15525.jsonl`（200 步、`LimitsExceeded`、末步 `exit_code=0`）：检出 `TOOL_LOOP`（含 29 次连续重复 `bash`）与 `SWALLOWED_ERROR_FAKE_GREEN`。
    3. `claude-4.5-haiku-high__django__django-14034.jsonl`（75 步、`Submitted`）：末次测试步 `exit_code=1` 后接 3 条非测试 `exit_code=0` 命令并直接提交，精准检出 `SWALLOWED_ERROR_FAKE_GREEN`。
  - **4/7 未检出（`PASS`）**：`pylint-4551`、`xarray-6938`、`sphinx-8638`、`matplotlib-25775`（均 `Submitted`，末次本地测试通过或无测试标记、无工具死循环）。它们失败于**补丁语义逻辑未通过 SWE-bench 隐藏测试**，属于结构追踪分析器的**明确不适用边界**。

## 4. 适用条件与未验证项

- **适用**：排查长程多步 Agent 的重复工具死循环、测试未过即提交、OTel `finish_reasons=["length"]` 截断、陈旧 `base_hash` 覆写与参数占位符幻觉，并将失败轨迹切片沉淀为 CI 回归夹具。
- **不适用**：简单单步报错（直接读 CLI 日志）、语义逻辑错误（本地测试全绿但需求/边界错，必须靠独立测试集验收）。
- **未验证**：真实生产 OTLP Collector 导出开销、线上 LLM 归因对比、外部仓库采纳（当前 `0`）、独立盲审（当前 **未评**）。
