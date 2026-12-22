# `06-hooks-and-guardrails.md` 路径守卫与 Stop Hook 双脚本跨仓实测

> **结论**：原样提取 [docs/06-hooks-and-guardrails.md](../06-hooks-and-guardrails.md)（L150–253）的 `guard_paths.py` 与 `Stop Hook` 两段脚本，在原生 Windows（Python `3.13.5`、Git `2.56.0.windows.1`、Node.js `v22.23.2`）跨 **`pallets/click`**（Python）与 **`ai/nanoid`**（JavaScript）两座外部公开仓实测 6 类真实场景，旧版在两仓均 **`0/6`** 失效（包含跨 CWD `sub/../.env` 绕过、子目录 `app/.env.local` 漏拦、坏 JSON `stdin` 退 `1` 放行、硬编码 `scripts/check_repo.py` 报错、未跟踪文件内容改动不刷新 digest 及 `stop_hook_active` 空 `pass` 死循环）。
> **修复**：已将按 `payload["cwd"]` 锚定路径、大小写与嵌套 basename 校验、坏输入 `rc=2` 失败关闭、未跟踪文件内容哈希（豁免 `.cache/`）、`STOP_VERIFY_CMD`/`sys.executable` 适配及同摘要失败熔断写回 `docs/06-hooks-and-guardrails.md`，两仓复验均 **`6/6`** 通过。
> **验证口径**：本记录属于**外部公开仓隔离副本实测**（零新增合成检查器）；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 环境与受测对象

- **日期与环境**：2026-12-12，原生 Windows，Git `2.56.0.windows.1`，Python `3.13.5`，Node.js `v22.23.2`。
- **实际读者入口**：[docs/06-hooks-and-guardrails.md](../06-hooks-and-guardrails.md)（`.hooks/guard_paths.py` 与命令型 `Stop Hook`）。
- **两座跨生态外部公开仓**（独立浅克隆至系统临时目录，测完即清，零污染本仓）：
  1. **主仓（Python）**：`pallets/click`（基线 `656c391b60`，验证命令为 Python 导入 `src/click` 断言）。
  2. **边界仓（JavaScript / Node）**：`ai/nanoid`（基线 `ca08cb09b1`，验证命令为真实 `node --test test/non-secure.test.js`）。

## 2. 修改前 vs 修改后 6 场景实测对照

| 场景 | 预期行为 | `pallets/click` 修改前 | `pallets/click` 修改后 | `ai/nanoid` 修改前 | `ai/nanoid` 修改后 |
|---|---|---|---|---|---|
| **G1 跨 CWD 相对路径穿越**（`sub/../.env`） | 阻断 `rc=2` | 绕过 **`rc=0`**（`0.073s`） | 拦截 **`rc=2`**（`0.071s`） | 绕过 **`rc=0`**（`0.070s`） | 拦截 **`rc=2`**（`0.067s`） |
| **G2 嵌套敏感文件补丁**（`apply_patch` 写 `app/.env.local`） | 阻断 `rc=2` | 绕过 **`rc=0`**（`0.063s`） | 拦截 **`rc=2`**（`0.067s`） | 绕过 **`rc=0`**（`0.066s`） | 拦截 **`rc=2`**（`0.067s`） |
| **G3 畸形 JSON `stdin`**（`{bad json`） | 失败关闭 `rc=2` | 抛异常退 **`rc=1`**（`0.075s`） | 拒绝 **`rc=2`**（`0.066s`） | 抛异常退 **`rc=1`**（`0.073s`） | 拒绝 **`rc=2`**（`0.070s`） |
| **S1 外部仓运行 `Stop Hook`**（无 `scripts/check_repo.py`） | 走 `STOP_VERIFY_CMD` 退 `0` | 缺文件报错 **`rc=2`**（`0.610s`） | 通过 **`rc=0`**（`0.626s`） | 缺文件报错 **`rc=2`**（`0.585s`） | 通过 **`rc=0`**（`0.917s`） |
| **S2 修改未跟踪文件内容**（同名 `new_helper_probe.txt`） | 摘要变化并重跑失败退 `2` | 摘要**未变化**（沿用旧绿灯） | 未改命中缓存 `rc=0`（`0.416s`），改后失效 `rc=2`（`0.531s`） | 摘要**未变化** | 未改命中缓存 `rc=0`（`0.410s`），改后失效 `rc=2`（`0.636s`） |
| **S3 `stop_hook_active=True` 死循环熔断** | 同失败工作树二次停止退 `0` 放行 | 持续 **`rc=2`**（`0.622s`） | 首轮 `rc=2` -> 次轮熔断 **`rc=0`**（`0.395s`） | 持续 **`rc=2`**（`1.175s`） | 首轮 `rc=2` -> 次轮熔断 **`rc=0`**（`0.878s`） |

## 3. 适用边界与未验证项

- **安全前提**：`STOP_VERIFY_CMD` 经 `shell=True` 执行，仅限受信任的本地 Hook 配置或 CI 环境变量，严禁拼接不可信输入。`guard_paths.py` 属于工具入参层路径拦截，不能替代 OS 级沙箱防御通过 Bash 重定向、符号链接或子进程绕过的写入。
- **性能边界**：`Stop Hook` 会读取所有未忽略的未跟踪文件内容计算 SHA-256；若仓库存在超大构建产物或数据集未写入 `.gitignore`，会显著拉长 Stop 耗时。
- **未验证项**：未在真实 Claude Code / Codex 交互进程内端到端挂载这两段 Hook 验证宿主事件协议变化；未在 macOS/Linux 上复跑新版脚本；独立盲评后端额度冷却中（**未评**）；**他仓采用 = 0**。
