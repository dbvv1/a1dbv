# 六篇核心指南严格 JSON 解析（防重复键与非有限常量走私）双仓实测

结论：六篇指南的内联收据、队列、Hook 与配置解析器原先直接使用 Python 默认 `json.loads()`，会静默接受重复键（后键覆盖前键）和 `NaN`／`Infinity`／`-Infinity`，与本仓 `scripts/validate_task.py`、`scripts/validate_relay.py`、`scripts/check_execution_snapshot.py`、`docs/08-multi-agent.md` 及 `docs/decisions/long-tasks.md` 的严格 RFC 8259 契约不一致。本轮统一补齐 `object_pairs_hook`（拒绝任意层级重复键）与 `parse_constant`（拒绝非有限常量），在 `bottle` 与 `oil-ui` 隔离 detached worktree 上的 16 项对照由 `1/16` 升至 `16/16` 通过。

验证范围：本轮为纯 CPU 离线确定性双仓实测（无在线 LLM 调用），他仓采用 `0`，独立盲评因评审端配额冷却未运行（标「未评」）。

## 根因与修改范围

Python 默认 `json.loads()` 按后键覆盖解析重复键并接受非标准常量 `NaN`、`Infinity`、`-Infinity`。当上游生产端写入畸形 JSON 或存在恶意输入时，控制面校验脚本会拒绝该文件，但以下六篇下游读者指南的内联入口仍会静默解析并继续执行：

- `docs/21-agent-patterns.md`：`precheck_sliding_replay.py`（`--receipt`）与 `verify_receipt.py`（`--receipt`、`--queue` JSONL）补齐 `_strict_json_loads`
- `docs/09-review-and-quality.md`：`triage_diff.py`（`_verify_receipt`）补齐重复键与非有限常量拒绝，并捕获 `(OSError, ValueError)` 返回 `stale_or_invalid`
- `docs/06-hooks-and-guardrails.md`：`guard_paths.py`（stdin Hook 输入）与 `stop_verify.py`（stdin Stop Hook 输入及 `ai_stop_receipt.json` 缓存，同时补 `utf-8-sig`）补齐 `_strict_json_loads`
- `docs/20-codex-long-horizon.md`：`parse_agent_payload` 拒绝重复键与非有限常量并捕获 `ValueError` 返回 `{}`
- `docs/02-models-and-cost.md`：`_load_json_object` 与 `_load_jsonl_objects` 补齐 `_strict_json_loads` 并捕获 `ValueError`
- `docs/22-agent-evaluation.md`：`--config` 解析器补齐重复键与非有限常量拒绝，捕获 `(OSError, ValueError)` 并以 `exit 2` 退出

## 双仓实测对照（`bottle` 与 `oil-ui` 隔离 detached worktree）

| 用例 | 指南与入口 | 注入输入 | 改前 | 改后 |
|---|---|---|---|---|
| C01 | `docs/21` `verify_receipt.py` | 重复键 `human_takeover` | 静默解析（FAIL） | `rc=2` 报重复键（PASS） |
| C02 | `docs/21` `verify_receipt.py` | `steps_used: NaN` | 静默解析（FAIL） | `rc=2` 报非有限常量（PASS） |
| C03 | `docs/21` `verify_receipt.py --queue` | JSONL 重复键 `tree_sha` | 非明确重复键拒收（FAIL） | `rc=2` 报重复键（PASS） |
| C04 | `docs/21` `precheck_sliding_replay.py` | 重复键 `human_takeover` | 落入下游字段报错（FAIL） | `rc=2` 报重复键（PASS） |
| C05 | `docs/21` `precheck_sliding_replay.py` | `elapsed_ms: Infinity` | 落入下游字段报错（FAIL） | `rc=2` 报非有限常量（PASS） |
| C06 | `docs/09` `triage_diff.py` | 重复键与 `Infinity` 收据 | 仅报 `invalid_env_fingerprint`（FAIL） | 均报 `invalid_receipt_json`（PASS） |
| C07 | `docs/06` `guard_paths.py` | `file_path` `.env` → `README.md` | `rc=0` 放行（FAIL） | `rc=2` 阻断（PASS） |
| C08 | `docs/06` `guard_paths.py` | stdin 含 `NaN` | `rc=0` 放行（FAIL） | `rc=2` 阻断（PASS） |
| C09 | `docs/06` `stop_verify.py` | 重复键 `stop_hook_active` | `rc=0` 放行（FAIL） | `rc=2` 阻断（PASS） |
| C10 | `docs/06` `stop_verify.py` | 缓存收据严格解析 + `utf-8-sig` | 缺失（FAIL） | 已补齐（PASS） |
| C11 | `docs/20` `parse_agent_payload` | 重复键 `status` / `score: NaN` / 正常对象 | 接受畸形输入（FAIL） | 拒畸形、保正常（PASS） |
| C12 | `docs/02` `_load_json*_objects` | 重复键 `cost_usd` / `tokens: NaN` / 正常对象 | 接受畸形输入（FAIL） | 拒畸形、保正常（PASS） |
| C13 | `docs/22` `--config` | 重复键 `template_dir` | 覆盖为后者才报空变异（FAIL） | `rc=2` 报重复键（PASS） |
| C14 | `docs/22` `--config` | `timeout_sec: Infinity` | 抛未捕获 Traceback（FAIL） | `rc=2` 报非有限常量（PASS） |
| C15 | `docs/21` `verify_receipt.py`（`oil-ui`） | 重复键 `steps_used` | 静默解析（FAIL） | `rc=2` 报重复键（PASS） |
| C16 | `scripts/validate_task.py` | 既有严格解析对照锚点 | `rc=0`（PASS） | `rc=0`（PASS） |

汇总：改前 `1/16` 通过（目标指南 `0/15`），改后 `16/16` 通过；六篇指南共 `8` 个内联 Python 代码块全部通过字节码编译。

## 适用边界与未验证项

- 本次修复仅覆盖 Python `json.loads` 入口，不涉及在线 LLM 运行时、跨模型按需 `SKILL.md` vs `AGENTS.md` 触发率配对或外部仓库采用（`他仓采用 = 0`）。
- 若下游使用非 Python 解析器（如 Node.js `JSON.parse` 或 `jq`），其重复键行为需单独在目标运行时核验（`JSON.parse` 默认后键覆盖且不支持 `NaN`/`Infinity`）。
- 独立盲评因 `agy`/`codex` 处于配额冷却未执行，已留存待评材料。

核实日期：2026-12-19。
