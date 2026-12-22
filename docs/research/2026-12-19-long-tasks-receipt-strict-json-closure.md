# `docs/decisions/long-tasks.md` 交接与树收据严格 JSON 收官

- 日期：2026-12-19
- 范围：补齐 `docs/decisions/long-tasks.md#py1` 内两处遗漏的裸 `json.loads()`（`L415` `_verify_linked_tree_receipt` 与 `L749` `validate_receipt`），将原本局部在 `_load_plan_write_scope`（`L563`）内的重复键与非有限常量校验上提为模块级 `_strict_json_loads()` 统一复用。
- 关联规则：`AGENTS.md`（在问题的正确层级整体改对、合并重复逻辑、公开仓库零本机路径）。

## 根因与改动

此前 `docs/decisions/long-tasks.md#py1` 仅在解析派发计划（`plan_path`）时启用了 `object_pairs_hook` 与 `parse_constant`，而读取 `tree_receipt_path` 与 `receipt_path` 时仍使用默认 `json.loads()`，使重复键（如 `{"human_takeover": true, "human_takeover": false}`）或 `NaN`/`Infinity` 可绕过严格 JSON 契约。

- 上提 `_strict_json_loads(raw, *, parse_float=None)`，统一拒绝重复键（`ValueError: duplicate key`）与非有限常量（`ValueError: non-finite constant`）。
- `_verify_linked_tree_receipt` 与 `validate_receipt` 改用 `_strict_json_loads` 并将 `except` 由 `json.JSONDecodeError` 放宽为 `(OSError, ValueError)`。
- `_load_plan_write_scope` 复用 `_strict_json_loads(..., parse_float=Decimal)`，消除重复定义。

## 实证与离线门禁

- **全仓活动 `docs/` AST 扫描**：`ACTIVE_DOCS_EXTRA_HITS=0`（无裸 `json.loads()`、无 `Popen(shell=True)`、无 `os.system`/`os.popen`）。
- **行为探针与自检**：
  - `docs/decisions/long-tasks.md#py1 --selftest`：`{"selftest": "passed", "checks": 7}`（`rc=0`）
  - `C01_DUP_RECEIPT=PASS`（`receipt_path` 重复键 -> `rc=1`、`duplicate key`）
  - `C02_NAN_RECEIPT=PASS`（`receipt_path` 含 `NaN` -> `rc=1`、`non-finite constant`）
  - `C03_DUP_TREE_RECEIPT=PASS`（`tree_receipt_path` 重复 `human_takeover` -> 拒收）
  - `C04_INF_TREE_RECEIPT=PASS`（`tree_receipt_path` 含 `Infinity` -> 拒收）
- **仓库静态门禁**：`scripts/check_repo.py` `1402` 文件 `0` 错误；`scripts/check_public.py` `1803` 文件 `0` 命中；`git diff --check` 零问题。

## 未验证边界与说明

- 本轮仅验证确定性 AST 扫描、内联脚本自检与 4 个严格 JSON 负向探针，未在真实多 Agent 在线运行中复现恶意篡改收据攻击。
- `scripts/research/*.py` 中历史调研脚本的 `json.loads` 未纳入本轮修改范围。
- 独立换序盲评：待 `agy`/`codex` 429 配额冷却恢复后补评，本轮记 `UNREVIEWED`；`他仓采用 = 0`。
