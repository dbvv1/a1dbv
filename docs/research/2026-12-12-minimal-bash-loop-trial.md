# 极简纯 Shell Agent 循环（`mini-swe-agent` 模式）修改前后实测记录

**结论**：从 `docs/01-agents/open-source-agents.md` §5.1 逐字抽取 `run_minimal_bash_loop` 在临时真实 Git 仓库上执行 10 项对照测试，原 24 行版本仅通过 **2/10**（任务套件 A 0/6 + 边界套件 B 2/4，用时 `5.38s`），暴露 Windows `/bin/bash` 直接崩溃、多代码块静默执行/CRLF 失配、无步超时保护、步数截断时 `git diff` 漏捕新建未跟踪文件、子串误判 `COMPLETE_TASK` 与缺独立验证门禁等 6 类缺陷；将跨平台加固版写回 `docs/01-agents/open-source-agents.md` 后复测 **10/10**（套件 A 6/6 + 套件 B 4/4，用时 `8.75s`，返工 `0` 次）。
**证据分层与适用边界**：本记录属于**本地读者入口代码 + 临时真实 Git 仓库实测（桩模型）**；真实线上 LLM 多轮对话、真实 SWE-bench 评测与 OS/容器级沙箱隔离标为**未验证**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 读者入口与实验条件

- **读者入口**：`docs/01-agents/open-source-agents.md` §5.1 中 `run_minimal_bash_loop` 代码块（修改前 24 行 / 1379 字节；修改后 66 行 / 3417 字节）。
- **执行方式**：直接从 Markdown 抽取原文并在临时 `git init` 仓库（含初始提交 `app.py`）上分别驱动修改前/后函数，验证退出状态、消息回传、超时恢复、新建文件收官捕获与独立验证器拦截。

## 2. 修改前后对照结果（Suite A + Suite B）

| 编号 | 套件 | 场景描述 | 预期结果 | 修改前（Before） | 修改后（After） |
| --- | --- | --- | --- | --- | --- |
| T1 | A | Windows 主机基础执行 `echo COMPLETE_TASK` | `submitted (steps=1)` | **FAIL**（`FileNotFoundError: /bin/bash`） | **PASS** |
| T2 | A | 单轮返回 2 个代码块应拒收；随后 CRLF 单块应放行 | 第 1 轮报错回传，第 2 轮 `submitted` | **FAIL**（`/bin/bash` 崩溃且原正则不拒多块、不认 CRLF） | **PASS** |
| T3 | A | 单步子进程超时（`timeout_s=1`，命令休眠 3s）后第 2 步恢复 | 捕获超时并回传 LLM，第 2 步 `submitted` | **FAIL**（无 `timeout_s` 参数且未捕获 `TimeoutExpired`） | **PASS** |
| T4 | A | 步数耗尽时仅创建了未跟踪新文件 `new_fix.py` | `step_cap_with_patch` | **FAIL**（`/bin/bash` 崩溃且 `git diff` 漏捕未跟踪文件） | **PASS** |
| T5 | A | 输出包含子串 `TODO_COMPLETE_TASK_LATER` | 不得提前提交，直到单独一行 `COMPLETE_TASK` | **FAIL**（`/bin/bash` 崩溃且子串判定会误触发） | **PASS** |
| T6 | A | 输出中文与符号 UTF-8 文本（`中文验收✓`） | 正常解码并 `submitted` | **FAIL**（`/bin/bash` 崩溃且未指定 `encoding="utf-8"`） | **PASS** |
| B1 | B | 无改动步数耗尽返回 `exhausted`；已跟踪改动返回 `step_cap_with_patch` | 两者均命中 | **PASS** | **PASS** |
| B2 | B | `verifier_cmd` 拦截未修代码就喊 `COMPLETE_TASK`，修好后再放行 | 第 1 轮打回，第 2 轮 `submitted` | **FAIL**（无 `verifier_cmd` 参数） | **PASS** |
| B3 | B | 非法 `max_steps<=0` 或不存在的 `workdir` | 抛出 `ValueError` | **FAIL**（静默返回 `exhausted` 或透出底层异常） | **PASS** |
| B4 | B | 零 `assert` 依赖（`python -O` 行为一致） | `has_assert=False` | **PASS** | **PASS** |

- **汇总**：修改前 `0/6 + 2/4 = 2/10`（用时 `5.38s`）→ 修改后 `6/6 + 4/4 = 10/10`（用时 `8.75s`，0 次返工）。

## 3. 写回读者入口的有效改法

1. **跨平台 Shell 与 UTF-8 洁净环境**：Windows 使用 `shell=True`，POSIX 使用 `shutil.which("bash") or "/bin/sh"`；剥离 `BASH_ENV`/`ENV`，统一 `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8` 与 `encoding="utf-8", errors="replace"`。
2. **严格单块提取与超时恢复**：使用 `BASH_BLOCK.findall(reply)` 要求 `len(blocks) == 1` 并兼容 `bash`/`sh` 与 CRLF；捕获 `TimeoutExpired`（返回 `rc=124`）与 `OSError`（返回 `rc=127`）作为观测反馈给模型，避免整轮崩溃。
3. **独立行完成信号 + 可选 `verifier_cmd` 门禁**：要求 `stdout` 存在独立整行 `COMPLETE_TASK` 才进入提交判定；配置 `verifier_cmd` 时仅退出码 `0` 才放行 `submitted`，非零结果打回下一轮。
4. **全量工作树收官捕获**：步数截断时改用 `git status --porcelain`，同时保留已跟踪修改与新建未跟踪文件。

## 4. 适用边界与未验证项

- **已验证范围**：跨平台单步执行、多代码块拒收、超时捕获、未跟踪新文件收官捕获、子串防误判与独立验证器拦截。
- **未验证范围**：真实线上大模型多轮调用、上下文窗口压缩以及 OS/容器级命令隔离（生产运行必须把该循环放进非特权容器或 MicroVM）；**他仓采用 = 0**。
