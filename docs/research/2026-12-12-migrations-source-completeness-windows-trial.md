# 原生 Windows 三座公开开源仓实测 `migrations.md` 源码完整性指引（2026-12-12）

**结论**：原版 [`docs/decisions/migrations.md`](../decisions/migrations.md) L123 的源码核对命令在原生 Windows（Git `2.56.0.windows.1`，默认 `core.autocrlf=true`、`core.symlinks=false`、`core.quotepath=true`）实跑 `psf/requests@76dfda3dbb` 时暴露 **4 类真实失败**：① 干净克隆上 4 份上游 `i/crlf` 文件被 `git hash-object --path` 误报哈希漂移且 `git check-attr -a` 返回空；② `--name-only` 隐匿 2 处退化为文本占位的 `120000` 证书软链接（`hash-object` 仍假绿）；③ `git rev-parse '<SHA>:sub\file'` 遇反斜杠退出 `128`；④ 默认 `core.quotepath=true` 把非 ASCII 文件名八进制转义致磁盘判缺。改用 `git -c core.quotepath=false ls-tree -r --full-tree <SHA>` + `git ls-files --eol` + `git diff --quiet <SHA> -- <path>` 后，在 `psf/requests`、`pallets/click` 与 `cli/cli` 三仓均 0 误报且完整保留稀疏检出与真实改写检出能力。
**证据层级**：外部公开开源仓库实测（3 仓共 2,035 跟踪文件）+ 临时非 ASCII 仓复验；**他仓采用 = 0**，独立外部盲评 = **未评**。

> 核查日期：2026-12-12  
> 关联读者入口：[docs/decisions/migrations.md](../decisions/migrations.md)（L123–126）  
> 运行环境：Windows 原生 Git `2.56.0.windows.1`（`core.autocrlf=true`，`core.symlinks=false`），Python 3.13.5

## 1. 改前基线 vs 改后指引对照（未修改上游源码，真实浅克隆入口）

| 维度 / 任务 | 改前原版 `migrations.md` L123 | 改后校准指引 | 耗时 / 返工 |
| :--- | :--- | :--- | :--- |
| **任务 1（主对照）**：`psf/requests@76dfda3dbb`（Apache-2.0，130 文件，浅克隆 `--depth 1`） | 干净工作树 `4/130` 误报哈希不匹配（`.github/ISSUE_TEMPLATE/{Bug_report,Custom,Feature_request}.md`、`docs/make.bat`），`git check-attr -a` 为空导致排障死路；`--name-only` 隐匿 `2` 处 `120000` 软链接（`tests/certs/mtls/client/ca`、`tests/certs/valid/ca`）且 `hash-object` 假绿 | `ls-files --eol` 立即识别 `i/crlf w/crlf attr/`；`git diff --quiet <SHA> -- <path>` 在 4/4 干净文件返回 `0`，真实改写 `docs/make.bat` 后返回 `1`；完整 `ls-tree` 暴露 `2` 处 `120000` 软链接；`sparse-checkout set docs` 下 `git status` 干净但 `ls-tree` 检出 `88/130` 缺文件 | `5.35s`；改前需二次排查 `ls-files --eol` 与 `--no-filters`，改后 0 返工 |
| **任务 2（边界复验 #1）**：`pallets/click@656c391b60`（BSD-3-Clause，179 文件，`--depth 1`） | `0/179` 误报（该仓无 `i/crlf` 与 `120000` 软链接） | `0/179` 误报；`sparse-checkout set docs` 下 `git status` 干净但 `ls-tree` 检出 `128/179` 缺文件 | `3.31s`，0 返工 |
| **任务 3（边界复验 #2）**：`cli/cli@402901daf9`（MIT，1,726 文件，`--depth 1`） | `0/1,726` 误报（该仓无 `i/crlf` 与 `120000` 软链接） | `0/1,726` 误报 | `0.62s`（克隆后核验），0 返工 |
| **补充边界（反斜杠与非 ASCII 路径）** | `git rev-parse '<SHA>:sub\hello.txt'` 报 `fatal: path ... exists on disk, but not in ...`（退出 `128`）；`core.quotepath=true` 将 `中文说明.md` 输出为 `"\344\270\255..."` 致磁盘存在性检查返回 `False` | 统一 POSIX `/` + `-c core.quotepath=false` 后 `rev-parse` 返回 `0`、磁盘存在性检查返回 `True` | `<0.5s`，0 返工 |

## 2. 关键根因记录

1. **为什么 `psf/requests` 的 4 份文件让原版 `hash-object --path` 误报而 `git check-attr -a` 查不到**：`git ls-files --eol -- docs/make.bat` 输出 `i/crlf w/crlf attr/`，说明上游把 CRLF 字节直接存进了 Git blob 对象且未配 `.gitattributes`。在 Windows 默认 `core.autocrlf=true` 下，`git hash-object --path=docs/make.bat -- docs/make.bat` 会对 `w/crlf` 执行 clean 过滤转成 LF，算出的 `c1c75b5e298e` 必然与对象库里的 `480cd1fcd46b`（`--no-filters` 原始哈希一致）不匹配；而 `git diff --quiet <SHA> -- <path>` 能正确识别索引/对象库本就是 `i/crlf`，干净时返回 `0`、真实改动时返回 `1`。
2. **为什么 `--name-only` + `hash-object` 会漏掉 Windows 失效软链接**：在 `core.symlinks=false` 下，Git 把 `120000` 软链接写盘为内容等于目标路径的普通文本文件（如 `../../expired/ca/`），该文本字节的 blob 哈希恰好等于 `120000` 对象哈希，导致只看 `--name-only` 与 `hash-object` 的读者完全察觉不到证书目录软链接已在 Windows 退化。

## 3. 适用边界与未验证声明

- **适用边界**：`hash-object --path` 误报仅在「上游对象库含 `i/crlf` 字节 + 本机 `core.autocrlf=true`」交叉时触发（`psf/requests` 命中 4/130，`pallets/click` 0/179，`cli/cli` 0/1,726）；`git diff --quiet <SHA> -- <path>` 需在仓库内针对已检出工作树执行，若需脱离 Git 索引独立验外部解压目录，仍需结合 `ls-files --eol` 区分 `i/crlf` 与 `i/lf`。
- **未验证**：未在含 Git LFS 过滤器、Git 子模块（`160000`）嵌套更新或完整跨大版本迁移 PR 合并流中端到端实测；独立外部盲评为**未评**，**他仓采用 = 0**。
