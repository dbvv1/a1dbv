# 长程波次收据与滑动重放串联实测（`docs/20` → `docs/21`）

- **结论**：将 [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md)（`unattended_wave_runner.py`）的输出直接接入 [`docs/21-agent-patterns.md`](../21-agent-patterns.md)（`current_worktree_sha` + `validate_receipt` + `precheck_sliding_replay`）后，两项真实跨指引任务与边界检查通过率由修改前 **`2/10`（`5.226s`）** 升至修改后 **`10/10`（正常 `12.957s` / `python -O` `13.285s`，返工 `0` 次）**。
- **核心修复**：① `docs/20` 新增 `--receipt-out`/`--gate-id`/`--env-fp` 输出标准 `TreeBoundVerificationReceipt`（成功与失败波次均如实落盘，绝不伪造 `passed`）；② `docs/21` `current_worktree_sha()` 对齐 `*__pycache__*` 与 `pending_approvals.jsonl` 排除规则，消除 Python 仓树哈希漂移；③ `docs/21` 补齐 `task_id`/`cmd` 强校验与完整 CLI（退出码 `0/1/2`），杜绝缺文件或畸形 JSON 时静默返回 `0`。
- **证据口径**：本地真实临时 Git 仓库离线实测；线上真实 LLM 多波次运行与第三方 CI 尚未验证；外部仓库采用数 = `0`；独立盲评未评（`UNREVIEWED`）。

---

## 1. 实测背景与失败基线

长程无人值守开发常见链路为：先按 `docs/20` 运行单波次 `unattended_wave_runner.py` 获取验证结果，再按 `docs/21` 用 `validate_receipt` 与 `precheck_sliding_replay` 在收口前核验树哈希一致性与主干滑动失效。修改前直接串联两页脚本暴露出四类真实断裂：

1. **收据契约不兼容**：`docs/20` 仅输出自定义波次摘要（无 `task_id`/`head_sha`/`tree_sha`/`env_fingerprint`/`human_takeover`/`checks[]`），无法直接交给 `docs/21` `validate_receipt` 验收。
2. **树哈希口径漂移**：`docs/20` 计算 `verified_tree_sha` 时排除了 `*__pycache__*` 与 `pending_approvals.jsonl`，而 `docs/21` `current_worktree_sha` 使用裸 `git add -A`，导致 Python 测试生成字节码后误报 `stale_tree_sha`。
3. **`docs/21` 缺少 CLI 入口与 `task_id` 校验**：直接命令行调用 `docs/21` 校验脚本时无 `__main__` 入口，缺失收据或畸形 JSON 会静默退出 `0`（CI 假绿）；且 `validate_receipt()` 未校验 `task_id` 非空，违背同页 JSON Schema 的 `minLength: 1` 约束。
4. **读者入口缺少双向实测回链**：两页正文均未链向跨指引串联实测记录。

---

## 2. 前后对照结果（原生 Windows · Python 3.13 / Git 2.56）

| 场景编号与检查项 | 修改前 | 修改后（正常 / `-O`） | 关键实证 |
|---|---:|---:|---|
| T1-1 波次运行器产出 `docs/21` 合规收据且 CLI 验绿 | FAIL (`rc20=2`) | PASS (`rc20=0`, `rc21=0`) | `--receipt-out` 生成标准收据，函数与 CLI 双绿 |
| T1-2 含 `__pycache__` 与 `pending_approvals.jsonl` 树哈希一致 | FAIL | PASS (`509bc6d7...`) | 两脚本算得 40 位 `tree_sha` 逐位一致 |
| T1-3 主干 `main` 滑动推进后旧收据自动判失效 | FAIL | PASS (`stale_tree_sha`) | `precheck_sliding_replay` 标记 `requires_reverify=true`，旧收据对 `merged_tree_sha` 拒收 |
| T1-4 失败波次如实写 `failed` 收据且被 `docs/21` 拒收 | FAIL (`rc20=2`) | PASS (`rc20=1`, `rc21=1`) | 失败波次写入 `status="failed"`，不会被误当绿灯 |
| T1-5 测后改动 1 字节即触发 `stale_tree_sha` 拦截 | FAIL (`rc20=2`) | PASS (`rc20=0`, `rc21=1`) | 修改跟踪文件后 `docs/21` CLI 立即拦截 |
| T1-6 `docs/20` 与 `docs/21` 双向实测链接 | FAIL (`0/2`) | PASS (`2/2`) | 两处实际读者入口均可直达本实测页 |
| T2-7 拒绝空 `task_id`、布尔冒充整数与 `human_takeover=true` | FAIL (`ok_empty_tid=true`) | PASS (`invalid_task_id`) | 修复 `task_id=""` 漏检，保留 bool/人工接管阻断 |
| T2-8 拒绝 `not_run`、`tests_ran=0`、`tests_skipped>0` | PASS | PASS | 保持对未运行/零用例/跳过测试的硬拒收 |
| T2-9 `docs/21` CLI 缺失文件 / 畸形 JSON / 非 Git 仓退 `rc=2` | FAIL (`rc=0/0/0`) | PASS (`rc=2/2/2`) | 补齐 CLI 与退出码分离，消除静默假绿 |
| T2-10 第二真实仓含空格与中文路径冲突精准检出 | PASS | PASS (`clean=false`) | 冲突列表精准返回含空格与中文的相对路径 |

---

## 3. 适用边界与未验证范围

- **适用场景**：本地或 CI 中采用 `docs/20` 无人值守波次运行器并需在收口前按 `docs/21` 强校验树哈希收据与主干滑动冲突的 Git 仓库。建议将 `--receipt-out` 指向 `<git-dir>` 或仓外状态目录，避免收据文件本身污染工作树哈希。
- **不适用边界**：`current_worktree_sha()` 默认仅排除 `pending_approvals.jsonl` 与 `*__pycache__*`；若测试脚本在仓库内生成其他未写入 `.gitignore` 的临时缓存目录（如自定义 `.cache_tmp/`），需先加入 `.gitignore` 或通过 `exclude_patterns` 显式排除。
- **未验证项**：未在真实在线 LLM 多波次长跑、Linux/macOS 容器或第三方外部仓库生产 CI 中运行；外部仓库采用数 = `0`；独立盲评未执行（`UNREVIEWED`）。
