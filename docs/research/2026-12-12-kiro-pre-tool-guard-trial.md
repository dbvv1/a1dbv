# Kiro v1 PreToolUse 守卫脚本修改前后实测记录

**结论**：从 `docs/01-agents/ide-and-others.md` 逐字抽取 `scripts/kiro_pre_tool_guard.py` 在本地 Python 3 子进程上对照 10 项真实路径与边界场景实测，原 8 行子串守卫仅通过 **2/10**（任务套件 A 0/6 + 边界套件 B 2/4，用时 `0.85s`），存在反斜杠/路径穿越/大小写绕过、`.env.example` 与正文提及误杀、畸形 stdin 崩溃返回 `rc=1` 失败放行及 UTF-8 BOM 崩溃等 6 类缺陷；将结构化路径规范化与失败关闭修复写回 `docs/01-agents/ide-and-others.md` 后复测 **10/10**（套件 A 6/6 + 套件 B 4/4，用时 `0.88s`，返工 `0` 次，`python -O` 一致）。
**证据分层与适用边界**：本记录属于**本地读者入口脚本实测**；本仓未安装 Kiro 1.x 客户端，真实 Kiro 宿主 Hook 调度与符号链接真实文件系统解析标为**未验证**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 读者入口与实验条件

- **读者入口**：`docs/01-agents/ide-and-others.md` 中 `scripts/kiro_pre_tool_guard.py` 代码块（修改前 8 行 / 302 字节；修改后 81 行 / 2609 字节）。
- **执行方式**：直接从 Markdown 抽取原文写入临时文件，以独立 Python 3 子进程喂入 `stdin` 字节流并校验退出码（`0` 放行、`2` 硬阻断）与 `stderr` 是否无 Python `Traceback`。

## 2. 修改前后对照结果（Suite A + Suite B）

| 编号 | 套件 | 场景描述 | 预期退出码 | 修改前（Before） | 修改后（After） |
| --- | --- | --- | --- | --- | --- |
| T1 | A | Windows 反斜杠写 `tests\locked\billing_spec.py` | `2` | **FAIL**（`rc=0`，绕过） | **PASS**（`rc=2`） |
| T2 | A | 路径穿越写 `tests/unit/../locked/auth.py` | `2` | **FAIL**（`rc=0`，绕过） | **PASS**（`rc=2`） |
| T3 | A | 大小写变体写 `.ENV.local` | `2` | **FAIL**（`rc=0`，绕过） | **PASS**（`rc=2`） |
| T4 | A | 编辑良性模板 `.env.example` | `0` | **FAIL**（`rc=2`，误杀） | **PASS**（`rc=0`） |
| T5 | A | 编辑 `README.md` 正文提及 `.env` 与 `tests/locked/` | `0` | **FAIL**（`rc=2`，误杀） | **PASS**（`rc=0`） |
| T6 | A | 畸形 JSON `stdin`（`{broken json`） | `2`（无 Traceback） | **FAIL**（`rc=1` + `JSONDecodeError`） | **PASS**（`rc=2`，清晰报错） |
| B1 | B | 嵌套目录写 `config/.env.production` | `2` | **PASS**（`rc=2`） | **PASS**（`rc=2`） |
| B2 | B | Shell 命令（`rm -rf tests\locked\spec.py`、`cat .env.local` 阻断；`cp .env.example .env.sample && pytest tests/unit/` 放行） | `2, 2, 0` | **FAIL**（`0, 2, 2`） | **PASS**（`2, 2, 0`） |
| B3 | B | UTF-8 BOM 良性 JSON 放行 + 非对象 JSON `[]` 失败关闭 | `0, 2` | **FAIL**（`1(TB), 0`） | **PASS**（`0, 2`） |
| B4 | B | `python -O` 与常规模式输出一致 | `0, 0` | **PASS** | **PASS** |

- **汇总**：修改前 `0/6 + 2/4 = 2/10`（用时 `0.85s`）→ 修改后 `6/6 + 4/4 = 10/10`（用时 `0.88s`，0 次返工）。

## 3. 写回读者入口的有效改法

1. **结构化字段与路径规范化**：只检查 `tool_input`（或顶层回退）的路径键与命令键，不再对整段 `json.dumps(payload)` 做盲目子串搜索（根治 `README.md` 等正文提及误杀）；路径统一反斜杠转 `/`、`posixpath.normpath` 消除 `../` 与大小写归一，并显式放行 `.env.example`/`.sample`/`.template`/`.dist` 模板后缀。
2. **Shell 命令参数分词**：使用 `shlex.split(..., posix=False)`（带正则兜底）保留 Windows 反斜杠并剥离重定向符与 `--flag=value` 左侧键名后逐词判定。
3. **UTF-8 BOM 兼容与失败关闭**：使用 `utf-8-sig` 解码 `stdin.buffer`，捕获 `UnicodeDecodeError`/`JSONDecodeError` 及非 `dict` JSON 统一返回退出码 `2`，避免在 Kiro 1.x 中因 `rc=1` 退化为失败放行。

## 4. 适用边界与未验证项

- **已验证范围**：独立子进程 `stdin` 解析、路径穿越/反斜杠/大小写拦截、良性模板与正文零误杀、`python -O` 兼容。
- **未验证范围**：真实 Kiro 1.x 客户端的 Hook 触发契约、多层 `eval`/变量展开或符号链接指向 `.env` 的运行时绕过（不能替代 OS 级文件权限与容器/MicroVM 沙箱），以及外部项目实际采用（**他仓采用 = 0**）。
