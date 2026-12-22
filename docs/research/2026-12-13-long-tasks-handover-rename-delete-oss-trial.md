# 长任务交接回执跨模块重命名与删除实测（2026-12-13）

**结论：原 `docs/decisions/long-tasks.md` 中的 `verify_handover_receipt` 在跨模块重命名（`git mv`／未暂存 `mv`）与纯文件删除（`git rm`）任务上存在二律背反死锁——漏列旧路径报退出码 `7`（未声明脏改动），列入 `deliverables` 又报退出码 `2`（文件缺失），导致两座未改上游开源仓 16 组对照仅通过 `4/16`。**
新增可选 `removed_paths` 声明并在 `_parse_porcelain_z()` 中区分实际删除/重命名旧路径（`D` 与 `R` 旧路径）后，同两仓 16 组对照提升至 **`16/16`**，旧版无 `removed_paths` 字段的常规单文件编辑回执保持 **`2/2` 向后兼容**，两座主仓全程保持零改动（`dirty=0`）。
**分层标注**：本记录为**他仓实做**（隔离 detached worktree）；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 受测读者入口与真实缺陷

- **读者入口**：`docs/decisions/long-tasks.md`（`verify_handover_receipt`）
- **原实现根因**：
  1. `_parse_porcelain_z()` 将 `git status --porcelain=v1 -z` 中 `R`（重命名）的旧路径与 `D`（删除）路径统一并入 `changed_paths`，却未区分哪些路径已合法移除。
  2. `verify_handover_receipt()` 强制要求 `deliverables` 非空且每项必须在磁盘存在且非空（否则退出 `2`），随后将 `changed_paths - declared_set` 全部判为未声明脏改动（退出 `7`）。
  3. 真实子代理一旦完成跨模块重命名或清理删除，无论是否将旧路径写入 `deliverables` 都无法通过验收。

## 2. 跨生态上游仓 Before vs After 对照

环境：原生 Windows（Python `3.13.5`、Node `v22.23.2`、Git `2.56.0.windows.1`），所有修改均在隔离 `git worktree add --detach` 中执行并随即清理，主仓全程保持干净：

- **Node.js 仓**：`fastify/fast-uri@e1f3ccc` — 3 文件跨模块重命名 `lib/utils.js` → `lib/uri-utils.js`，同步更新 `index.js` 与 `lib/schemes.js` 的 `require` 路径，经 `node -e` 消费者解析验证通过；纯删除任务使用 `git rm LICENSE`。
- **Python 仓**：`bottlepy/bottle@4bf4816` — 3 文件跨模块重命名 `test/tools.py` → `test/test_helpers.py`，同步更新 `test/__init__.py` 与 `test/test_environ.py` 的导入路径，经 `python -m unittest test.test_environ` 消费者测试通过；纯删除任务使用 `git rm AUTHORS`。

| 场景（两仓各 8 项，共 16 项） | 预期退出码 | 修改前（`fast-uri` / `bottle`） | 修改后（`fast-uri` / `bottle`） | 说明 |
|---|---:|---|---|---|
| 暂存跨模块重命名（`git mv` + `removed_paths`） | `0` | `7` / `7`（失败） | `0` / `0`（通过） | 消费者测试通过；原脚本将旧路径误判为未声明脏改动 |
| 暂存重命名但把旧路径写入 `deliverables`（死锁对照） | `2` | `2` / `2`（通过） | `2` / `2`（通过） | 证实不可通过把已删除旧路径塞进 `deliverables` 绕过 |
| 暂存重命名夹带未声明临时文件 `undeclared_stray.tmp` | `7` | `7` / `7`（通过） | `7` / `7`（通过） | 保住未声明脏改动拦截不退化 |
| 未暂存重命名（普通 `mv` + `removed_paths`） | `0` | `7` / `7`（失败） | `0` / `0`（通过） | 覆盖 porcelain ` D` + `??` 组合 |
| 纯文件删除清理（`git rm`，`deliverables: []`） | `0` | `2` / `2`（失败） | `0` / `0`（通过） | 允许 `deliverables` 为空但 `removed_paths` 非空 |
| 虚假删除：声明仍存在于磁盘的跟踪文件 | `6` | `2` / `2`（未命中 `6`） | `6` / `6`（通过） | 拦截“声称已删但文件仍在磁盘” |
| 虚假删除：声明 `HEAD` 中从未存在的文件 | `6` | `2` / `2`（未命中 `6`） | `6` / `6`（通过） | 拦截凭空编造的删除清单 |
| 越权删除：`removed_paths` 指向 `.git/HEAD` | `5` | `2` / `2`（未命中 `5`） | `5` / `5`（通过） | 保持 `.git` 元数据与路径逃逸拦截 |
| **合计** | — | **4/16** | **16/16** | 另加两仓无 `removed_paths` 键常规编辑兼容 **2/2** |

## 3. 适用边界与未验证项

- **适用范围**：单子代理在 Git 工作树／linked worktree 中完成跨模块重命名、重构或文件删除后的交接回执校验。
- **未验证边界**：
  1. 未测试 Git 子模块（`160000` gitlink）目录移除或跨文件系统符号链接替换场景。
  2. 未测试仅大小写变更的重命名（如 Windows 默认 `core.ignorecase=true` 下 `Foo.py` → `foo.py`）。
  3. 仅验证交接回执契约本身，不替代目标仓库完整测试套件、跨 worktree 语义整合或独立盲评。
