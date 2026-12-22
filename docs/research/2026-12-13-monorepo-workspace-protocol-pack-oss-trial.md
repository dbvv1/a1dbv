# Monorepo `workspace:*`／`workspace:^` 发行协议两仓对照实测

- 结论：`pnpm` monorepo 子包若声明 `workspace:*` 或 `workspace:^` 依赖，在子包目录执行 `npm pack` 仍会返回 `rc=0` 假绿，却把 `workspace:` 协议原样留在 tarball 内，导致隔离消费者 `npm install` 报 `EUNSUPPORTEDPROTOCOL` 崩溃；且 `pnpm --filter <pkg> pack` 在 `pnpm@9.x` 会报 `Unknown option: 'recursive'`，跨版本稳妥做法是在目标子包目录执行 `pnpm --dir <pkg-dir> pack --pack-destination <out>` 并校验压缩包 `package/package.json` 零残留 `workspace:` 前缀。
- 实测对象：原生 Windows（Node `v22.23.2`、`npm 10.9.8`、`pnpm 11.21.0` + `corepack` 自动切换）上两座公开 `pnpm` monorepo——[`xyflow/xyflow@a50bf03`](https://github.com/xyflow/xyflow)（`pnpm@12.21.0`）与 [`floating-ui/floating-ui@c3042f1`](https://github.com/floating-ui/floating-ui)（`pnpm@9.6.0`），零人工注入代码改动。
- 适用边界：仅覆盖纯 JS/TS 的 `pnpm` workspace 协议打包与隔离消费安装；未测含原生 C/Rust 扩展编译的二进制 wheel。证据分层：**样板自测 0、他仓实做 2 仓、他仓采用 0、独立盲评未评**。

## 读者入口与改前失真路径

读者按 `docs/decisions/migrations.md#package-artifact-consumer-check` 旧版指引处理 `pnpm` monorepo 子包发布验收时，会在两处踩坑：

1. **沿用单仓 `npm pack --pack-destination <out>` 报 `rc=0` 假绿**：`npm pack` 不识别 `pnpm` workspace 协议，会在 `rc=0` 下产出含 `"@xyflow/system": "workspace:*"` 或 `"@floating-ui/utils": "workspace:^"` 的损坏 tarball；只要不放到仓外做隔离 `npm install`，工作树测试与打包命令全绿，发布或离线安装才爆 `EUNSUPPORTEDPROTOCOL`。
2. **跨版本 `pnpm --filter <pkg> pack` 不兼容**：在 `pnpm@12.21.0`（`xyflow`）上 `pnpm --filter @xyflow/react pack` 可通过，但换到 `packageManager: "pnpm@9.6.0"`（`floating-ui`）时，`pnpm --filter @floating-ui/core pack` 直接以 `rc=1` 失败并输出 `ERROR Unknown option: 'recursive'`。

## 两仓改前／改后实测对照

| 公开仓与子包 | 协议写法 | 改前路径（`npm pack`） | 改后路径（子包目录 `pnpm pack`） | 隔离消费者安装结果 |
| --- | --- | --- | --- | --- |
| `xyflow/xyflow@a50bf03` (`@xyflow/react@13.1.0`) | `"@xyflow/system": "workspace:*"` | `rc=0`（`0.69s`，133 文件，SHA `c6e0998db260152f`），仍残留 `workspace:*` | `rc=0`（`0.61s`，134 文件，SHA `9a467414dab172f3`），改写为 `"1.0.2"`（0 残留） | 改前 `rc=1`（`EUNSUPPORTEDPROTOCOL`，`2.90s`）；改后 `npm install --package-lock-only` 合并两 `.tgz` `rc=0`（`4.67s`，生成 lockfile） |
| `floating-ui/floating-ui@c3042f1` (`@floating-ui/core@1.8.0`) | `"@floating-ui/utils": "workspace:^"` | 裸跑因未建 `dist/` 在 `prepack: compat-exports` 报 `rc=1`；`--ignore-scripts` `rc=0`（`2.20s`，3 文件，SHA `5c6ac9150366a1c0`），仍残留 `workspace:^` | `pnpm --filter` 在 `pnpm@9.6.0` 报 `Unknown option: 'recursive'`（`rc=1`）；子包目录 `pnpm --config.ignore-scripts=true pack` `rc=0`（`0.93s`，3 文件，SHA `eb2be3f4c8911747`），改写为 `"^0.2.12"`（0 残留） | 改前 `npm install --offline` 合并两 `.tgz` `rc=1`（`EUNSUPPORTEDPROTOCOL`，`0.64s`）；改后 `npm install --offline` `rc=0`（`0.65s`，两子包落盘 `node_modules/@floating-ui/{core,utils}`） |

### 端到端未修改上游构建、单测与隔离消费者来源校验（`@xyflow/system@1.0.2`）

- 安装与构建：`pnpm --filter @xyflow/system install --frozen-lockfile`（`rc=0`，`20.39s`，281 包）后执行 `pnpm --filter @xyflow/system build`（`tsdown v0.23.7` 输出 4 文件 `592.62 kB`，`attw` 与 `publint` 均 0 问题，`18.31s`）。
- 未修改上游测试：`pnpm --filter @xyflow/system test`（`vitest run v4.1.12`）**5/5 测试文件、43/43 用例通过**（测试耗时 `0.81s`，整步 `2.13s`）。
- 仓外隔离消费者验证：
  - `npm install --offline --no-audit --no-fund <sys.tgz>` `rc=0`（`0.98s`）。
  - ESM 运行时：`import.meta.resolve('@xyflow/system')` 落入 `node_modules/@xyflow/system/dist/index.js`（`inConsumer: true`），导出 134 项，`rectToBox({x:10,y:20,width:100,height:50})` 返回 `{x:10,y:20,x2:110,y2:70}`（`0.21s`）。
  - 类型来源守卫：`tsc --noEmit --listFilesOnly`（`nodenext`）`rc=0`（`0.39s`），仅命中消费者内 `node_modules/@xyflow/system/dist/index.d.ts`（`xyDtsCount: 1`、`leakedCount: 0`）。

## 写回读者入口与未验范围

- 已将 `pnpm --dir <pkg-dir> pack --pack-destination <out>`、`package/package.json` 零 `workspace:` 断言与多 `.tgz` 合并安装规则写回 `docs/decisions/migrations.md#package-artifact-consumer-check`。
- 未验范围：含原生 C/Rust 扩展编译的二进制 wheel（跨平台 ABI / `cibuildwheel`）；本次结果仅完成两座外部公开仓本地实做，尚未在外部维护者 PR 中采用（`他仓采用 = 0`），也未经过未参与编写者的独立盲评（`未评`）。
