# 双仓实测：`docs/06` Stop Hook 范例在 `node --test` 与跳过用例下的伪绿漏洞与校准（2026-12-13）

**30 秒结论（他仓实做，双语种双外部公开仓）**：原样抽取 [`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md) 与 [`docs/21-agent-patterns.md`](../21-agent-patterns.md) 的可复制 Python 范例在 `ai/nanoid@ca08cb0`（Node 22 原生 `node --test`）与 `bottlepy/bottle@4bf4816`（Python 3.13 `unittest`）实跑后，确认两项结论：① `git add -A -- :(exclude)...` 在 Git `2.56.0` 下可正常执行并正确排除 `pending_approvals.jsonl`（未触发负 pathspec 报错）；② 但 `docs/06` Stop Hook 的 `_parse_test_counts` 与 `main()` 存在真实伪绿漏洞——在 `ai/nanoid` 上将 `63` 条真实通过的 `node --test` 压成 `ran=1`，并将「0 通过 + 1 跳过」伪造成 `ran=1, skipped=0` 以 `exit 0` 放行；在 `bottlepy/bottle` 上对 `@unittest.skip`（`Ran 1 test ... OK (skipped=1)`）同样 `exit 0` 放行。修复解析器与 `false_green` 门禁后，两仓跳过伪绿均以 `exit 2` 拦截且 `ai/nanoid` 准确计得 `63` 条通过用例。

- **证据层级**：**他仓实做**（`ai/nanoid@ca08cb0`、`bottlepy/bottle@4bf4816` 本地隔离克隆实跑，Python `3.13` / Node `22` / Git `2.56.0.windows.1`）；**样板自测**（本仓 4 项静态与链接检查）；**他仓采用**：`0`；**独立盲评**：`未评`。

## 1. 修改前后双仓实测对照

| 外部公开仓（原生测试命令） | 测试场景 | 原生命令输出与退出码 | 旧版 `docs/06` Stop Hook | 修复后 `docs/06` Stop Hook |
|---|---|---|---|---|
| `ai/nanoid@ca08cb0`<br>`node --test test/index.test.js` | 正常回归 | `rc=0`（`435.6ms`，`# pass 63 / # skipped 0`） | `ran=1, skipped=0`（丢计数，`exit 0`） | **`ran=63, skipped=0`**（`exit 0`） |
| `ai/nanoid@ca08cb0`<br>`node --test`（全 skip） | **跳过用例伪绿** | `rc=0`（`# pass 0 / # skipped 1`） | **`ran=1, skipped=0, exit 0`（静默伪绿）** | **`ran=0, skipped=1, exit 2`（拦截）** |
| `ai/nanoid@ca08cb0`<br>`node --test`（空测试文件） | 空文件边界 | `rc=0`（Node 22 将空文件自身计为 `# pass 1`） | `ran=1, skipped=0, exit 0` | `ran=1, skipped=0, exit 0`（runner 上游行为） |
| `bottlepy/bottle@4bf4816`<br>`python -m unittest test.test_environ` | 正常回归 | `rc=0`（`192.7ms`，`Ran 75 tests`） | `ran=75, skipped=0, exit 0` | **`ran=75, skipped=0, exit 0`** |
| `bottlepy/bottle@4bf4816`<br>`unittest`（`@unittest.skip`） | **跳过用例伪绿** | `rc=0`（`Ran 1 test ... OK (skipped=1)`） | **`ran=1, skipped=1, exit 0`（静默伪绿）** | **`ran=1, skipped=1, exit 2`（拦截）** |
| `bottlepy/bottle@4bf4816`<br>`unittest discover -s _empty_tests` | 空目录 0 测试 | `rc=5`（`Ran 0 tests ... NO TESTS RAN`） | `ran=0, exit 2`（依赖 Python 3.13 `rc=5`） | `ran=0, explicitZero=true, exit 2` |

### `current_worktree_sha` 排除路径专项核查（`docs/06`、`docs/09`、`docs/21`）

在两仓均执行了 `git add -A -- :(exclude)pending_approvals.jsonl :(exclude)*__pycache__*` 对比显式加 `.` 的对照：
- `ai/nanoid@ca08cb0`：两者均 `rc=0`（`303.5ms` vs `287.6ms`），产出完全一致的 SHA `e6490c9a5cc08663ad063767608acaec5cdaa652`，写入 `pending_approvals.jsonl` 后 SHA 保持不变，写入真实新文件 `real_new_file.txt` 后 SHA 立即变化。
- `bottlepy/bottle@4bf4816`：两者均 `rc=0`（`336.1ms` vs `363.0ms`），产出完全一致的 SHA `922922a8d8fc329efb5f0b3446eabb5f427097c1`，排除与新增检测行为完全一致。

## 2. 适用边界与未验证项

1. **合法平台跳过场景**：若项目确有按操作系统条件跳过的正当单测，可显式设置 `STOP_ALLOW_SKIPPED=1` 放行非零 `tests_skipped`，但默认必须关闭以防 Agent 通过加 `skip` 绕过失败用例。
2. **Node 22 空测试文件行为（已实测边界）**：`node --test` 对不含任何 `test()` 的空 `.test.js` 文件仍输出 `# pass 1` 与 `rc=0`，无法仅靠输出摘要与 1 条真实用例区分；需配合 `baseline_min_tests` 下限门禁（见 [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md)）防范删测。
3. **未验证项**：未在真实 Claude Code / Codex 实时宿主进程中挂载该 Stop Hook，也未在 Go (`go test`) / Rust (`cargo test`) 外部仓实测其输出格式；旧版本 Git（`< 2.38`）对无 `.` 的负 pathspec 兼容性未测。
