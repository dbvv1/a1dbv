# 多条件 `"exports"` 矩阵与消费侧 `tsc` 来源守卫两仓实测

**结论**：在两座含多条件／子路径 `"exports"` 的外部公开 TypeScript 仓（`isaacs/node-lru-cache@d8a9a5b` 与 `eemeli/yaml@528ef30`）上，沿用旧指引（仅单分支运行时检查或裸跑 `tsc --noEmit`）0/3 检出三类真实隐患：Node 22 `require(esm)` 把缺失的 `"require"` 分支静默放行成 `rc=0`、`.min.js` 缺 `"types"` 时运行时 `rc=0`、以及子路径缺 `.d.ts` 时 `tsc` 向上回溯父目录旧版 `node_modules/` 静默报 `rc=0`（实测泄漏 33 份父目录 `.d.ts`）。补入「双消费目录（ESM+CJS）输出目录前缀断言＋消费侧 `tsc --moduleResolution nodenext`＋`--listFilesOnly` 来源守卫」后，3 项负控全部检出、两仓正品全绿并跑通未修改 `yaml` `test:types` 与 `tests/doc` 834 项。有效改法已写回 [migrations.md](../decisions/migrations.md#package-artifact-consumer-check)。本实测属于「他仓实做」，**他仓采用 = 0**，**独立盲评未评**。

## 1. 被测仓库与环境

- **环境**：原生 Windows；Node `v22.23.2`、`npm 10.9.8`、Git `2.56.0.windows.1`（注：`lru-cache` 的 `prepare` 脚本为 `tshy && bash scripts/build.sh`，Windows `cmd.exe` 默认无 `bash` 会报退出 `1`，须将 Git Bash `usr/bin` 加入 `PATH` 后构建通过）。
- **被测仓库**：
  1. [`isaacs/node-lru-cache@d8a9a5b`](https://github.com/isaacs/node-lru-cache)（`lru-cache@11.6.0`，ISC）：`exports` 同时包含 `"."` 与 `"./raw"`，各自拆出 `"import"` 与 `"require"`，其下细分 `browser`/`react-native`/`node`/`types`/`default`（主入口指向 `index.min.js`，无同名 `index.min.d.ts`）。
  2. [`eemeli/yaml@528ef30`](https://github.com/eemeli/yaml)（`yaml@3.0.0-2`，ISC）：ESM-only，`rolldown -c` 构建，`exports` 包含 `"."`、`"./util"` 与 `"./package.json"`。

## 2. 改前 vs 改后实测对照

| 编号 | 仓库与测试场景 | 改前路径结果（假绿／漏检） | 改后路径结果（检出／通过） | 用时 |
| --- | --- | --- | --- | --- |
| **1** | `lru-cache@11.6.0`：去掉 `"exports"` 中的 `"require"` 分支（仅留 `dist/esm/`） | 裸跑 CJS `require('lru-cache')` 因 Node 22 `require(esm)` 返回 `rc=0`（`naive_rc0_val=1`），假绿 | CJS 消费目录断言 `require.resolve` 落进 `/dist/commonjs/`：`mainInCjs: false`、`rawInCjs: false`（`rc=2` 检出） | `<1.0s` |
| **2** | `lru-cache@11.6.0`：主入口 `"."` 去掉 `"types"`（仅留 `index.min.js`） | 仓外 ESM 运行时 `import('lru-cache')` 返回 `rc=0`（`rt_ok=1`），假绿 | 仓外消费侧 `tsc --noEmit --moduleResolution nodenext` 报 `TS7016: Could not find a declaration file for module 'lru-cache'`（`rc=2` 检出） | `<1.0s` |
| **3** | `yaml@3.0.0-2`：打包产物删去子路径 `dist/util.d.ts` | 仓外 ESM 运行时 `rc=0`；**裸跑 `tsc --noEmit` 亦返回 `rc=0`**（`--traceResolution` 证实向上回溯并加载父目录旧版 `node_modules/yaml@2.9.0`） | 追加 `tsc --listFilesOnly` 断言所有 `/node_modules/yaml/` 文件落在 `<consumer>/node_modules/yaml/`：检出 `33/35` 份 `.d.ts` 泄漏自仓外父目录（`all_in_consumer: false`） | `<1.0s` |
| **4** | `lru-cache@11.6.0` 正品 39 文件 tarball（SHA-256 `6098a1af...`） | 无 | ESM/CJS 双消费目录 `"."`＋`"./raw"` 运行时与 `nodenext` `tsc` 4/4 全绿（`rc=0`），`npm run build` `11.23s` | `11.23s`（build） |
| **5** | `yaml@3.0.0-2` 正品 17 文件 tarball（SHA-256 `aa4c3572...`） | 无 | 仓外 ESM `"."`＋`"./util"` 运行时、`nodenext` `tsc` 与 `--listFilesOnly`（`3/3` 均在消费目录，0 泄漏）全绿；未修改上游 `npm run test:types` `rc=0`、`vitest run tests/doc` **10 文件 834/834 通过** | `1.42s`（834 tests） |

## 3. 写回读者入口的实证改动

- **`docs/decisions/migrations.md#package-artifact-consumer-check`**：在第 3 步明确拆出「双模（ESM＋CJS）与子路径 `"exports"` 双消费目录验收＋CJS 产物目录前缀断言（防 Node 22 `require(esm)` 假绿）」以及「消费侧 `tsc --moduleResolution nodenext`＋`--listFilesOnly` 来源守卫（防父目录 `node_modules/` 静默回溯）」。

## 4. 证据分级与未验证边界

- **样板自测**：本仓 5 项校验门（`check_repo`、`check_public`、`test_template_portability` 常规与 `-O`、`git diff --check`）。
- **他仓实做**：上述两座外部公开仓多条件 `"exports"` 打包、双消费目录运行时与 `tsc` 来源守卫前后对照，以及未修改上游 `yaml` `test:types` 与 `tests/doc` 834 项通过（注：`yaml` 全量 `vitest run` 24 文件中 22 文件 991 项通过，2 文件受 Windows 环境影响未细追；`lru-cache` 上游自定义测试器 `ubq` 未在 Windows 全量跑通）。
- **他仓采用**：`0`。
- **独立盲评**：**未评**。
- **仍未验证的边界**：含原生 C/Rust 扩展编译的二进制 wheel／addon，以及 monorepo `workspace:*` 协议改写与多包联合发布。
