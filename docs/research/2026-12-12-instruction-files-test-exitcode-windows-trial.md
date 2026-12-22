# 2026-12-12 实测：原生 Windows 与跨生态选测命令退出码及 0 用例空跑边界（`docs/decisions/instruction-files.md` L211–213）

- **结论**：原指引仅给 Bash `set -o pipefail` 示例，在原生 Windows PowerShell 5.1 中直接报错（退出 `1`）；朴素管道 `| Select-Object -Last 8` 会将 `pytest` 的退出码 `4`（过期路径）和 `5`（0 用例）压成 `1`，而 `$ErrorActionPreference='Stop'` 叠加 `2>&1` 会把正常向 `stderr` 输出摘要的 `python -m unittest` 全绿套件（17/17 过）误杀成退出 `1`。跨到 Node.js `v22.23.2`（`ai/nanoid`）时，`node --test --test-name-pattern=<无匹配>` 即使在 `pipefail` 与保 `$LASTEXITCODE` 下仍退出 `0` 且将空文件壳计为 `# pass 1`（真值为 `13`），必须核对实际命中用例数。
- **零新增合成检查器**：本轮直接按实际读者入口 `docs/decisions/instruction-files.md` L211–213 在 `pallets/click`、本仓 `tests/test_check_repo.py` 与 `ai/nanoid` 实跑对照，未新增任何合成检查脚本，有效改法已写回该决策页。
- **验证分层与边界**：属**原生 Windows（PowerShell 5.1 / Git Bash / Python 3.13.5 / Node `v22.23.2`）外部公开仓与本仓实测**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**（本地盲评后端额度冷却中）；未测 PowerShell 7 (`pwsh`) 的 `$PSNativeCommandUseErrorActionPreference` 默认差异。

## 1. 环境与实际读者入口

- **实际读者入口**：`docs/decisions/instruction-files.md` L211–213（试跑指令里的选测命令、退出码与实跑数量核验）
- **运行环境**：原生 Windows、PowerShell `5.1.26100.10068`、Git Bash、Python `3.13.5`、`uv 0.11.7`（隔离运行 `pytest`）、Node.js `v22.23.2`
- **真实目标仓库**：
  1. 主任务仓：`pallets/click`（BSD-3-Clause，`tests/test_formatting.py`，47 个真实用例）+ 本仓 `tests/test_check_repo.py`（`unittest`，17 个真实用例）
  2. 跨生态边界仓：`ai/nanoid`（MIT，`test/non-secure.test.js`，`node --test`，13 个真实用例）

## 2. 修改前 vs 修改后对照（失败路径、返工与耗时）

### 2.1 Python 生态：`pallets/click`（`pytest`）与本仓（`unittest`）

| 场景 | 直接运行退出码 | Bash 无 `pipefail` | Bash `pipefail` | PS5.1 朴素 `Select-Object` | PS5.1 改后保 `$LASTEXITCODE` | 耗时（PS5.1 改后） | 结论 |
|---|---:|---:|---:|---:|---:|---:|---|
| `click` 过期路径 `tests/nonexistent_module.py` | **4** | **0（假绿）** | **4** | 1（吞掉 `4`） | **4** | 1.19s | 改后精准保 `4` 与末尾 `no tests ran` |
| `click` 无匹配过滤 `-k totally_nonexistent_xyz` | **5** | **0（假绿）** | **5** | 1（吞掉 `5`） | **5** | 1.31s | 改后精准保 `5` 与 `47 deselected` |
| `click` 真实通过 `tests/test_formatting.py` | **0** | 0 | 0 | 0 | **0** | 1.28s | 末尾显示 `47 passed in 0.08s` |
| 本仓 `unittest` 真实通过 `tests/test_check_repo.py` | **0** | — | — | — | **0**（17 tests OK） | 1.63s | 若开 `$ErrorActionPreference='Stop'` + `2>&1` 误崩为 **`1`** |
| 本仓 `unittest` 无匹配 `-k` / 空 `discover` | **5** | — | — | — | **5**（0 tests） | 0.46–0.51s | Python 3.13 `unittest` 0 用例退 `5`；须用 `ForEach-Object { "$_" }` 才可见 `stderr` 摘要 |

- **修改前直接粘贴 Bash 语法到 PS5.1**：执行 `(set -o pipefail; ... | tail -n 8)` 立即报语法错误（`rc=1`），读者必须返工改写。

### 2.2 跨生态边界：`ai/nanoid`（Node.js `v22.23.2` `node --test`）

| 场景 | PS5.1 朴素管道 | PS5.1 改后保 `$LASTEXITCODE` | Git Bash `pipefail` | 耗时 | 实测输出关键行 |
|---|---:|---:|---:|---:|---|
| 过期路径 `test/nonexistent.test.js` | 1 | **1** | **1** | 0.51s | `Could not find 'test/nonexistent.test.js'` |
| 无匹配过滤 `--test-name-pattern=totally_nonexistent_xyz test/non-secure.test.js` | **0** | **0** | **0** | 0.55s | 内部 `1..0`，但文件壳被计为 **`# tests 1 / # pass 1 / # fail 0`** |
| 真实通过 `test/non-secure.test.js` | 0 | **0** | **0** | 0.84s | `# pass 13 / # fail 0` |

- **关键跨生态反例**：`node --test` 在 `--test-name-pattern` 零命中时，即便退出码完全未丢失（PS5.1 与 Bash `pipefail` 均保留原退出码 `0`），末尾汇总仍打印 `# pass 1`（文件级子测试外壳）。读者与 Agent 若只验“退出 `0` 且 `# pass >= 1`”，会把 0 用例空跑误判为测试通过。

## 3. 适用边界与未验证项

- **适用**：维护 `AGENTS.md` / `CLAUDE.md` 测试入口、在 Windows PowerShell 5.1 或 Git Bash 中裁剪 `pytest` / `unittest` / `node --test` 日志的读者。
- **不适用 / 未验证**：
  - 未实测 PowerShell 7 (`pwsh`)、Jest/Vitest 或 Cargo `nextest` 的零用例退出码行为；
  - 本轮仅验证指令中的选测入口与退出码保真，未跑 LLM 端到端重放；独立盲评未评，他仓采用 = 0。
