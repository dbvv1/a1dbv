# 跨仓实测：`git write-tree` 裸命令伪绿陷阱与独立临时索引（`GIT_INDEX_FILE`）全工作树回执校准（2026-12-13）

**30 秒结论（他仓实做，双语种双外部公开仓）**：直接按旧版 `docs/20-codex-long-horizon.md`（L87）与 `docs/00-state-of-ai-coding.md`（L234）字面运行裸 `git write-tree` 签发验收回执，在 `ai/nanoid`（Node/ESM，`ca08cb0`）与 `bottlepy/bottle`（Python，`4bf4816`）两座外部公开仓中均出现 **100% 静默伪绿**——因为裸 `git write-tree` 仅哈希暂存区（`.git/index`），对「跑完测试后未暂存的破坏性修改」与「新增未跟踪文件」完全盲视；改用**独立临时 `GIT_INDEX_FILE` 复制当前索引 + `git add -A` + `git write-tree`（随后删除临时索引）**后，两座仓在两类漂移场景下均 **100% 立即拦截**（`~285–326ms`），不污染真实 `.git/index` 暂存状态，且对 `.gitignore` 覆盖的测试/构建缓存保持稳定不误报。

- **证据层级**：**他仓实做**（在本地克隆的 2 座外部公开仓 `ai/nanoid@ca08cb0`、`bottlepy/bottle@4bf4816` 原生复现，Git `2.56.0.windows.1` / `win32-x64`）；**样板自测**（本仓 4 项静态与链接检查）；**他仓采用**：`0`；**独立盲评**：`未评`。

## 1. 问题起点与实际读者入口

本仓两条高频读者入口此前存在表述偏差：
- [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md)（30 秒结论表及 3.1 节 L87）：将波次门禁简写为“绑定 `git write-tree`”，并声称“任何一字节改动（含权限位、新未跟踪文件与符号链接）都会立即使旧 Tree SHA 回执失效”。
- [`docs/00-state-of-ai-coding.md`](../00-state-of-ai-coding.md)（第 5 节就绪度五项自检表）：简写为“验收结果绑定 `git write-tree` 40 位 Tree SHA”。

尽管本仓后续完整 Python 范例脚本（如 `docs/06-hooks-and-guardrails.md`、`docs/09-review-and-quality.md`、`docs/20-codex-long-horizon.md` 底部代码）内部传入了隔离 `GIT_INDEX_FILE` 环境变量，但读者在速查表或核心原理节直接照搬裸 `git write-tree` 到自己的 Shell / Hook 时，恰好会掉入同一节 L85 警告的“先跑测试后顺手改文件”伪绿陷阱。

## 2. 修改前后双仓实测对照（旧指引 vs 新指引）

在两座外部公开仓的干净克隆上执行 4 组对照（不修改源仓，测试后清理临时克隆）：
- **旧指引**：直接执行 `git write-tree`
- **新指引**：复制 `<git-dir>/index` 到临时文件 `tmp_idx` → `GIT_INDEX_FILE=<tmp_idx> git add -A` → `GIT_INDEX_FILE=<tmp_idx> git write-tree` → 删除 `tmp_idx`

| 外部公开仓（基线提交 / 原生测试） | 场景 | 真实测试结果 | 旧指引（裸 `git write-tree`） | 新指引（临时 `GIT_INDEX_FILE` + `git add -A`） | 耗时（旧 / 新） |
|---|---|---|---|---|---|
| `ai/nanoid@ca08cb0`<br>`node --test test/index.test.js` | 基线干净树 | `rc=0`（`393ms`） | `e6490c9a5cc0...` | `e6490c9a5cc0...`（与基线一致） | `90ms` / `313ms` |
| `ai/nanoid@ca08cb0` | **场景 1：跑测后未暂存破坏 `index.js`**（`M index.js`） | **`rc=1`（失败，`118ms`）** | `e6490c9a5cc0...`（**静默伪绿**） | `9cf4dc46e168...`（**立即失效拦截**，真实暂存区未动） | `~90ms` / `285ms` |
| `ai/nanoid@ca08cb0` | **场景 2：新增未跟踪文件 `scratch_helper.js`**（`??`） | — | `e6490c9a5cc0...`（**静默伪绿**） | `8b569124f56e...`（**立即失效拦截**，真实暂存区未动） | `~90ms` / `304ms` |
| `ai/nanoid@ca08cb0` | **场景 3a：写入 `.gitignore` 缓存 `coverage/tmp-report.json`** | `git check-ignore rc=0` | `e6490c9a5cc0...`（不变） | `e6490c9a5cc0...`（**稳定不误报**） | — |
| `bottlepy/bottle@4bf4816`<br>`python -m unittest test.test_environ` | 基线干净树 | `rc=0`（`187ms`） | `922922a8d8fc...` | `922922a8d8fc...`（与基线一致） | `93ms` / `326ms` |
| `bottlepy/bottle@4bf4816` | **场景 1：跑测后未暂存破坏 `bottle.py`**（`M bottle.py`） | **`rc=1`（失败，`177ms`）** | `922922a8d8fc...`（**静默伪绿**） | `d1e9ae4413a0...`（**立即失效拦截**，真实暂存区未动） | `~93ms` / `319ms` |
| `bottlepy/bottle@4bf4816` | **场景 2：新增未跟踪文件 `scratch_note.py`**（`??`） | — | `922922a8d8fc...`（**静默伪绿**） | `755b3858195f...`（**立即失效拦截**，真实暂存区未动） | `~93ms` / `286ms` |
| `bottlepy/bottle@4bf4816` | **场景 3a：写入 `.gitignore` 缓存 `__pycache__/tmp_cache.pyc`** | `git check-ignore rc=0` | `922922a8d8fc...`（不变） | `922922a8d8fc...`（**稳定不误报**） | — |

**额外实测发现（场景 3b：真实 `.git/index` 保护）**：当工作区同时存在已暂存改动（`git add`）与未暂存二次修改时，新指引算出的全工作树 SHA 与仅含暂存区的 `git write-tree` SHA 不同，且 `git diff --cached --stat` 前后完全一致（两仓均为 `1 file changed, 2 insertions(+)`），不会把未暂存修改偷偷塞进用户的真实暂存区。注意：单独运行裸 `git write-tree` 会顺带刷新真实 `.git/index` 内的 `TREE` 缓存扩展字节，而隔离 `GIT_INDEX_FILE` 完全不写真实 `.git/index`。

## 3. 可直接复用的跨平台命令与适用边界

```bash
# POSIX (Linux / macOS / Git Bash)
tmp_idx="$(mktemp)"
trap 'rm -f "$tmp_idx"' EXIT
git_dir="$(git rev-parse --git-dir)"
[ -f "$git_dir/index" ] && cp "$git_dir/index" "$tmp_idx"
GIT_INDEX_FILE="$tmp_idx" git add -A
TREE_SHA="$(GIT_INDEX_FILE="$tmp_idx" git write-tree)"
```

```powershell
# PowerShell (Windows 原生)
$tmpIdx = [System.IO.Path]::GetTempFileName()
try {
  $gitDir = (git rev-parse --git-dir).Trim()
  $realIdx = Join-Path $gitDir 'index'
  if (Test-Path $realIdx) { Copy-Item $realIdx $tmpIdx -Force }
  $env:GIT_INDEX_FILE = $tmpIdx
  git add -A
  $treeSha = (git write-tree).Trim()
} finally {
  Remove-Item Env:GIT_INDEX_FILE -ErrorAction SilentlyContinue
  Remove-Item $tmpIdx -Force -ErrorAction SilentlyContinue
}
```

### 适用边界与未验证项

1. **`.gitignore` 覆盖路径的双刃剑（已验证）**：`git add -A` 会跳过 `.gitignore` 匹配的文件。对测试/构建缓存（`coverage/`、`__pycache__/`）这是期望行为（避免跑测产生缓存导致回执误失效）；但如果上游仓库把重要测试或配置目录写进了 `.gitignore`（例如部分仓库忽略 `/tests/` 或 `.env.local`），这些路径上的改动**不会**进入 Tree SHA，需要按需显式 `git add -f <path>` 或单独哈希关键文件。
2. **嵌套 Git 仓库 / 未初始化 Submodule（未在本轮实测）**：若工作树内包含带 `.git` 目录的嵌套子仓，`git add -A` 默认按 gitlink（子仓 HEAD SHA）记录，无法感知嵌套子仓内部未提交的脏文件；多子仓工程需对子仓分别计算工作树 SHA。
3. **超大仓库耗时与对象库膨胀（未在本轮实测）**：本轮两座仓均为轻量公开仓（`~300ms`）；在包含数万文件或大体积未忽略二进制产物的单仓中，高频 `git add -A` 会向 `.git/objects` 写入松散 blob（依赖后续 `git gc` 回收），仅适合在波次门禁签发/校验节点调用，不建议在每次保存文件时轮询触发。
