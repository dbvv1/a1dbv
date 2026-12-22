# 实测：Vitest `-t` 0 命中假绿与 PowerShell 5.1 严格模式选测退出码（2026-12-13）

**结论**：在未改上游源码的 `xyflow/xyflow@a50bf03`（Vitest `4.1.12`）与 `pillarjs/path-to-regexp@fa86f57`（Vitest `5.0.5`）上，`vitest run -t <无匹配> --passWithNoTests=false` 均以退出码 `0` 静默跳过全部用例（`0 passed / 43 skipped`、`0 passed / 425 skipped`），且 JSON 报告仍标 `success: true`；在 Windows PowerShell 5.1 `$ErrorActionPreference='Stop'` 下，旧版 `instruction-files.md` L213 片段会把全绿 `unittest` 误杀为退出 `1`、把真实退出码 `2` 吞成 `1`。写回 `--reporter=json` 校验 `numPassedTests >= 1` 与 PowerShell 局部切换 `Continue` 后，6 项修改前后对照由 `2/6` 升至 `6/6`（独立盲评：未评；他仓采用：0）。

## 证据分类（严格区分）

- **他仓实做（未改上游源码，直接运行上游原生 Vitest 套件）**：
  - `xyflow/xyflow@a50bf03`（`packages/system`，`vitest@4.1.12`，共 5 个测试文件 / 43 项用例）
  - `pillarjs/path-to-regexp@fa86f57`（`src/index.spec.ts`，`vitest@5.0.5`，共 1 个测试文件 / 425 项用例）
- **本仓／原生终端实测（样板自测）**：
  - `a1dbv-core` `python -m unittest tests/test_template_portability.py`（5 项测试，正常摘要写 `stderr`）与 `node -e "console.error(...); process.exit(2)"`，在原生 Windows PowerShell 5.1（`powershell.exe -NoProfile -NonInteractive`）实跑。
- **他仓采用**：`0`（本轮未向外部仓库提交改动或 PR）。
- **独立盲评**：`未评`（当前会话无独立外部评审通道）。

## 修改前后对照结果（Before `2/6` → After `6/6`）

环境：Windows 原生环境、Node `v22.23.2`、Python `3.13.5`、Windows PowerShell 5.1。实际读者入口：`docs/decisions/instruction-files.md`（“何时不适用，怎么知道该改了”选测命令段）。

| 用例 | 实测仓库 / 运行器 | 预期 | 修改前退出码与现象 | 修改后退出码与现象 | 用时（前 → 后） |
| --- | --- | --- | --- | --- | --- |
| `C1` | `xyflow/xyflow@a50bf03` (`vitest@4.1.12`) `-t __NO_SUCH_TEST__` | 非零拦截 0 命中假绿 | 退出 **`0`**（FAIL：即便加 `--passWithNoTests=false` 仍显示 `43 skipped (43)`） | 退出 **`5`**（PASS：`{"passed":0,"failed":0,"skipped":43}`） | `2.28s` → `2.44s` |
| `C2` | `xyflow/xyflow@a50bf03` (`vitest@4.1.12`) `-t returns` | 退出 `0` 且 `passed > 0` | 退出 **`0`**（PASS：`3 passed / 40 skipped`） | 退出 **`0`**（PASS：`{"passed":3,"failed":0,"skipped":40}`） | `2.22s` → `2.39s` |
| `C3` | `pillarjs/path-to-regexp@fa86f57` (`vitest@5.0.5`) `src/index.spec.ts -t __NO_SUCH_TEST__` | 非零拦截 0 命中假绿 | 退出 **`0`**（FAIL：即便加 `--passWithNoTests=false` 仍显示 `425 skipped (425)`） | 退出 **`5`**（PASS：`{"passed":0,"failed":0,"skipped":425}`） | `1.43s` → `1.46s` |
| `C4` | `pillarjs/path-to-regexp@fa86f57` (`vitest@5.0.5`) `src/index.spec.ts -t stringify` | 退出 `0` 且 `passed > 0` | 退出 **`0`**（PASS：`24 passed / 401 skipped`） | 退出 **`0`**（PASS：`{"passed":24,"failed":0,"skipped":401}`） | `1.52s` → `1.46s` |
| `C5` | `a1dbv-core` PowerShell 5.1 `$ErrorActionPreference='Stop'` + 全绿 `unittest` | 退出 `0` 并输出尾部摘要 | 退出 **`1`**（FAIL：抛出 `NativeCommandError`，未执行到 `$rc = $LASTEXITCODE`） | 退出 **`0`**（PASS：输出 `Ran 5 tests ... OK`） | `0.87s` → `0.89s` |
| `C6` | PowerShell 5.1 `$ErrorActionPreference='Stop'` + `stderr` 退出 `2` | 保留原退出码 `2` 并输出尾行 | 退出 **`1`**（FAIL：`NativeCommandError` 吞掉 `2` 且跳过尾行） | 退出 **`2`**（PASS：输出 `FAIL: assertion error`） | `0.38s` → `0.38s` |

## 根因与写回实际入口的改法

1. **为什么 `--passWithNoTests=false` 拦不住 `vitest run -t <无匹配>`**：
   - `--passWithNoTests=false` 在 0 个测试文件被收集时生效（例如 `vitest related` 路径失配，见[2026-12-13 `vitest related` 实测](./2026-12-13-vitest-related-silent-zero-oss-trial.md)）。
   - 使用 `-t` 过滤用例名时，Vitest 已收集并导入了测试文件（`numTotalTests` 为 `43` / `425`），仅将不匹配的用例标为 `skipped`（JSON 字段为 `numPendingTests`），最终仍判定 `success: true` 并返回退出码 `0`。
   - **写回改法**：在 `docs/decisions/instruction-files.md` 补上 Vitest `-t` 门禁——同时传 `--reporter=default --reporter=json --outputFile=<tmp.json>`，并用一行 `node -e` 校验 `r.success && r.numFailedTests === 0 && r.numPassedTests >= 1`（否则退出 `5`）。
2. **为什么 PowerShell 5.1 旧片段在严格脚本里仍误杀**：
   - 旧文档只在括号里提示“勿在 `$ErrorActionPreference='Stop'` 下对 `unittest` 用 `2>&1`”，但正文给出的命令本身没有保护；一旦粘贴进带 `$ErrorActionPreference = 'Stop'` 的 CI 或工具包装脚本，原生进程任何一行 `stderr` 都会在 `& ... 2>&1` 处直接抛出终止异常，`$rc = $LASTEXITCODE` 根本来不及执行。
   - **写回改法**：在 `docs/decisions/instruction-files.md` 直接给出 `try / finally` 局部切换 `$ErrorActionPreference = 'Continue'` 的可复制写法。

## 适用边界与未覆盖范围

- **适用**：Vitest `4.x` / `5.x` 的 `-t` 按名选测，以及 Windows PowerShell 5.1 下调用原生测试进程（`unittest`、`pytest`、`node`、`vitest`）。
- **未覆盖边界**：
  - 未在 PowerShell 7+（`$PSNativeCommandUseErrorActionPreference` 默认与 5.1 不同）或 Jest `--testNamePattern` / `go test -run` / `cargo test <filter>` 上同批实测。
  - 若单个测试文件里刻意存在预期 `0` 通过（例如全套 `it.skip` 占位文件），`numPassedTests >= 1` 会按设计报错，需由人工显式豁免。
- **未参与编写的验收**：本轮未获得外部独立盲评，结论仍以本地实测回执为准。
