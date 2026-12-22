# Brownfield Blast-Radius & Golden-Master Characterization Gate

零第三方依赖（纯 Python 3 标准库 + JS/TS 可选调用本机 Node.js `v22.6+`）离线门禁，用于在遗留代码库（Brownfield）AI 改写或迁移前完成两项前置核验：

1. **静态爆炸半径分级（`blast-radius`，支持 Python 与 JS/TS/ESM）**：扫描目标 `.py` 或 `.ts`/`.tsx`/`.mts`/`.js`/`.mjs` 模块，计算仓内精确扇入调用方数量（Python 识别 `__init__.py` 门面重导出与动态脚本加载；JS/TS 剥离 JSDoc/字符串、忽略 `import type`、解析仓内 `package.json` `@scope/pkg` 工作区包与多跳 `index.*` 桶重导出，并隔离跨目录同名 `utils`）、函数圈复杂度以及 7 类隐式副作用标记（`global_state`、`env_mutation`、`file_or_db_io`、`network_io`、`non_determinism`、`dynamic_exec`、`broad_except`），输出 `AUTO` / `REVIEW` / `HUMAN_GATE` 分级。
2. **黄金主表征测试对比器（`characterize`，支持 Python 与 Node/TypeScript）**：回放正常、边界、异常与历史怪癖（legacy quirk）JSON 用例，严格比对返回值（含 `Decimal` 刻度、`-0.0`/`+0.0`、`NaN`）、异常类型及入参对象/列表原地修改快照（`input_mutation`），拦截「编译绿 + happy-path 绿、边缘语义静默漂移」的 AI 改写。

## 分级阈值

- **`AUTO`**：扇入 `<= 1` 且最高函数圈复杂度 `< 8` 且隐式副作用类别 `== 0`。
- **`REVIEW`**：扇入 `>= 2` 或最高函数圈复杂度 `>= 8` 或存在 `>= 1` 类隐式副作用。
- **`HUMAN_GATE`**：扇入 `>= 5` 或最高函数圈复杂度 `>= 15` 或隐式副作用类别 `>= 3` 或含 `dynamic_exec` 或（扇入 `>= 3` 且副作用类别 `>= 2`）。

## 快速运行

```bash
# 1. 运行内置确定性自测（常规与 python -O 均完整执行 32 项检查，0 assert）
python experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py --selftest
python -O experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py --selftest

# 2. 对 Python 或 TypeScript/ESM 模块执行只读爆炸半径扫描
python experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py blast-radius packages/utils/src/index.ts --repo-root packages --json

# 3. 对遗留函数与候选重构执行 Golden-Master 表征门禁（漂移退出码 2，0 用例/缺失符号/越根路径退出码 1）
python experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py characterize --legacy old_mod.ts:clamp --candidate new_mod.ts:clamp --cases cases.json --json
```

## 边界说明

- 静态扇入扫描不覆盖运行期字符串拼接动态导入、复杂 `tsconfig` 自定义路径别名或跨语言 RPC；原生 TS `characterize` 需 Node.js `v22.6+`（`--experimental-strip-types`），涉及打包器插件或浏览器 DOM 的模块请用项目原生测试框架。
- 调研与四仓实测记录见 [`docs/research/2026-12-12-brownfield-modernization-and-characterization-gate-audit.md`](../../docs/research/2026-12-12-brownfield-modernization-and-characterization-gate-audit.md) 与 [`docs/research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md`](../../docs/research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md)（他仓采用 = `0`，独立盲评未评）。
