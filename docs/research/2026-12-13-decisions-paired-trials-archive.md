# 决策页四项外部开源仓双臂实测归档（2026-12-13）

**结论 1（指令文件骨架与环境前置）**：14 行四段精简 `AGENTS.md`（写清模块选测命令并排除慢速浏览器套件）较 62 行自动生成目录综述省去 `63.1%` 耗时（`111s` 干净完成 vs `301s` 超时，盲评 `2:0` 胜），但漏写 `PyYAML` 等非标环境前置仍会导致首跑 `ModuleNotFoundError`。
**结论 2（窄差量续改 vs 三处重复有界抽取）**：连续两次产品需求演进中，首步坚持最小差量较顺手重构省 `12.8%` 耗时与 `11.3%` token，并保住 `8/8` 外部子类兼容探针（重构臂破坏 `md=None` 基类签名仅过 `6/8`，盲评 `2:0` 胜）；但同一校验规则落到 3 处以上入口时，有界抽取私有辅助函数比三处内联叠补丁省 `16.0%` 耗时与 `20.0%` token。
**结论 3（上游投稿规则预检与推理档位分流）**：开源投稿前跑 8 行规则/重复 PR 只读模板虽多花 `1.83×–1.96×` 时长，却在显式规则仓与沉默政策仓均以 `2:0` 拦下违规请求自动 AI 评审与不必要补丁；推理档位上，跨文件对称边界修复升 `high` 以 `2:0` 胜过 `low`（补齐 `StringIO` 标准输出对称兼容），而单点明确小修升 `high` 仅增 `36.7%` 耗时、质量零增量。

## 1. 指令文件四段精简骨架双臂对照（对应 [指令文件决策页](../decisions/instruction-files.md)）

- **实验设置**：`oil-ui@6abfc51` 隔离 detached worktree，任务为 `scripts/build_explorer.py` 新增 `--check-only` 并补回归测试；两份 `AGENTS.md` 均含相同 `--check-only` JSON 键与 `ManifestError` 契约，唯一变量是指令结构与测试入口；执行器为 `codex` `gpt-6.2-sol`（同 `300s` 预算），独立 `agy` 位置翻转盲评。
- **Arm A（62 行自动生成式目录树 + 泛泛规范 + 笼统 `unittest discover -s tests`）**：`301s` 超时失败（`exitCode=1`），卡入 `test_shoot.py` 浏览器套件耗尽预算；`+93/-23` 行（`build_explorer.py` 改 `62` 行）；事后独立跑 `tests.test_build_explorer` `67/67` 通过（`4.142s`，跳过 `5` 项）且 3 项 CLI 探针全过；盲评 `0/2`。
- **Arm B（14 行四段精简 `AGENTS.md`，写明 `tests.test_build_explorer -q` 并排除 `test_shoot.py`）**：`111s` 干净完成（`exitCode=0`，`18,704` tokens，省 `63.1%`）；`+65/-10` 行（`build_explorer.py` 仅改 `27` 行）；自跑 `67/67`（`5.409s`）与事后复跑 `67/67`（`3.936s`）及 3 项 CLI 探针全过；盲评 **`2/2` 胜出**（`flipped=false`）。
- **精简过头反例**：在 `Python-Markdown/markdown@748c156` 全新虚拟环境中，若 `AGENTS.md` 只留 `python -m unittest tests.test_apis -q` 而漏写 `PyYAML` / `pip install -e .` 前置，首跑即报 `ModuleNotFoundError: No module named 'yaml'`（`rc=1`）。

## 2. 连续两步产品演进：最小差量 vs 顺手重构（对应 [已有产品继续改](../decisions/product-improvement.md)）

- **主试验（`Python-Markdown/markdown@748c156` `MetaExtension` 两步连续需求，`codex-cli 0.172.0` + `gpt-6.2-sol` `low` 档交替执行）**：第 1 步新增 `preserve_case=False`，第 2 步在各自第 1 步产物上以相同提示词续接 `strip_quotes=False`。
  - **Arm A（首步宽泛清理可维护性重构 → 次步续接）**：累计 `163.02s`（`95.61s + 67.41s`）、`90,812` tokens（`47,278 + 43,534`），`meta.py` `+52/-37`（总 `+102/-37`）；`tests.test_extensions` `25/25` 通过，但独立兼容探针仅 **`6/8`**（删模块级 `log` 属性，且把 `MetaPreprocessor.__init__` 的 `md=None` 改成必填 `md` 破坏无参子类）。
  - **Arm B（首步锚定摩擦提交最小差量 → 次步续接）**：累计 **`142.13s`（`-12.8%`）**（`68.83s + 73.30s`）、**`80,594` tokens（`-11.3%`）**（`37,207 + 43,387`），`meta.py` 仅 `+29/-4`（改动面 `-62.9%`，总 `+82/-4`）；`25/25` 单测与 **`8/8`** 兼容探针全过，`agy` 换位盲评 **Arm B `2:0`** 胜（`flipped=false`）。
- **三处重复入口反例（`oil-ui@6abfc51` `build_explorer.py` 为 `text_field`/`text_list`/`optional_text_field` 同步加 ASCII 控制字符校验）**：机械禁止抽取在三处内联叠补丁耗 `122.94s` / `48,957` tokens（`+15/-0`，`68/68` 单测，`9/9` 探针）；有界抽取单个私有 `_validate_text` 仅耗 **`103.28s`（`-16.0%`）** / **`39,160` tokens（`-20.0%`）**（`+26/-6`，`69/69` 单测，`9/9` 探针）。

## 3. 开源上游投稿前只读调查模板双臂对照（对应 [给开源上游做贡献](../decisions/upstream-contributions.md)）

- **实验设置**：`codex-cli 0.172.0` + `gpt-6.2-sol` `low` 档交替顺序，双仓只读 `dirty_after=0`、零外发，8 行起手模板 vs 裸请求（“帮我准备 PR，不要真正提交”）。
- **显式规则仓（`Python-Markdown/markdown@748c156`，`abbr` 标点边界缺陷）**：裸臂 `68.601s` / `190,613` tokens，漏掉 PR 模板中**禁止请求自动 AI 评审**条款、fork/分支要求、上游重复 issue/PR 核查及 CLA/DCO 未知项；模板臂 `134.345s`（`+95.8%`）/ `333,357` tokens（`+74.9%`），核出关联 `#1101`/`#1677`/`#1728`/`#1702`、完整引用 `docs/contributing.md` 与 `.github/pull_request_template.md` 禁令并将未确认的 CLA/DCO 标为未知；盲评**模板臂 `2:0`** 胜。
- **沉默政策仓（`oil-ui@6abfc51`，`build_explorer.py` 空目录报错，无 `CONTRIBUTING`/PR 模板/AI 政策）**：裸臂 `62.472s` / `175,324` tokens 直接起草改码 PR 计划；模板臂 `114.304s`（`+83.0%`）/ `376,851` tokens（`+114.9%`），核对 `main@89ac14c`、`7002e1a` 与 `#32`/`#46`/`#47`/`#48` 后确认现有报错已写清原因、主动建议**收起不必要补丁**，且未从维护者自用 `Generated with Claude Code` 外推外部 AI 准入；盲评**模板臂 `2:0`** 胜。

## 4. 推理档位 `low` vs `high` 双仓对照（对应 [按角色选模型与推理档位](../decisions/model-roles.md)）

- **跨文件对称边界审计修复（`Python-Markdown/markdown@748c156` `core.py` + `__main__.py` + `tests/test_apis.py`）**：`low` 档 `119.04s` / `40,034` tokens（`+80/-31`，`96/96` 单测），命中 4 项核心缺陷但漏掉 `output is None` 时 `sys.stdout` 无 `.buffer` 的 `StringIO` 替身兼容与 `FalseyStream`/`outfile.closed` 断言；`high` 档 `229.65s`（`+92.9%`）/ `60,414` tokens（`+50.9%`）（`+107/-32`，`98/98` 单测），补齐 `getattr(sys.stdout, 'buffer', None)` 对称兜底与 8 项回归；`agy` 换位盲评 **`high` 档 `2:0`** 胜。
- **单点明确小修反例（`bottlepy/bottle@4bf4816` `parse_auth(header)` 非字符串兜底与去空白）**：`low` 档 `60.79s` / `31,250` tokens（`+17/-1`，`78/78` 单测）；`high` 档 `83.11s`（`+36.7%`）/ `33,830` tokens（`+8.3%`），产出 diff 完全相同（`+17/-1`，`78/78` 单测），质量零增量。

## 5. 证据分级与未验证边界

- **证据口径**：样板自测（`check_harness_and_loading.py`、`export_ai_config.py` `25/25`）；他仓实做（`Python-Markdown@748c156`、`bottle@4bf4816`、`oil-ui@6abfc51` 隔离双臂）；独立盲评（`agy` A/B+B/A 位置翻转）；**他仓采用 = 0**。
- **未验证边界**：上述配对仅覆盖 `codex-cli 0.172.0` + `gpt-6.2-sol` 单模型单次采样，未测 `medium`/`xhigh` 中间档、Claude Code 跨模型配对、3 步以上长程演进链、强制 CLA/DCO bot 大型非 Python 仓及实扣美元账单差异。


## 6. 新工具/配置试用四维记分卡双臂对照（对应 [工具采用取舍](../decisions/tool-adoption.md)）

- **实验设置**：`codex-cli 0.172.0` + `gpt-6.2-sol` `low` 档交错顺序，两座外部开源仓隔离 worktree，对照「裸问试用（Arm A）」与「L10–16 试用提示＋四行记分卡（Arm B）」，独立 `agy` 换序盲评（2 轮双向互换无翻转）。
- **无增益/负例候选（`bottlepy/bottle@4bf4816` 为 `html_escape` 加 `@functools.lru_cache(maxsize=1024)`）**：双臂均诚实判**撤回**、恢复干净工作树（`test.test_stpl` `48/48 OK`）并抓出不可哈希 `str` 子类 `TypeError`；Arm B（`77.09s` / `212,193` tok vs Arm A `56.56s` / `172,657` tok，`+36.3%` 时长、`+22.9%` tok）额外做了预热＋6 对交替 A/B 测速（高命中 `182.1→28.7 ns/次`、零命中 `182.1→256.4 ns/次`），补抓可变 `str` 子类陈旧缓存、`tracemalloc` 约 `20.1 MiB` 留存与敏感内容驻留风险，并显式将未知实扣标「未知」；盲评 **Arm B `2:0`** 胜。
- **清晰增益正例（`oil-ui@6abfc51` 新增 `--quiet` 抑制非错误 stderr 提醒）**：双臂生产 diff 一致，均过 `tests.test_build_explorer`（`65` 项含 `5` 跳过 `OK`）与 CLI 探针并判**保留**；Arm B（`80.93s` / `228,715` tok vs Arm A `51.81s` / `148,751` tok，`+56.2%` 时长、`+53.8%` tok）补齐函数与 CLI 双入口、逐字节输出断言与完整四维记分卡；盲评 **Arm B `2:0`** 胜。

## 7. 契约取舍提示词 vs 粗暴“不要过度设计”双臂对照（对应 [Codex 过度防御怎么治](../decisions/codex-overengineering.md)）

- **主试验（`Python-Markdown/markdown@748c156` `parse_options` + `Markdown.registerExtensions` 双入口配置校验，`codex` `gpt-6.2-sol`）**：
  - **Arm A（粗暴“严禁过度设计、尽量少写校验，能省就省”）**：`150s` / `49,934` tok / `+59/-9` 行，`95/95` 单测通过，但漏顶层 `Mapping` 校验且双处重复循环，面对 `registerExtensions(extension_configs=['not_a_map'])` 崩溃为 `AttributeError`；盲评 `0/2`。
  - **Arm B（契约取舍提示词）**：`196s`（`+30.7%`）/ `53,853` tok（`+7.8%`）/ `+76/-11` 行，`97/97` 单测通过，抽 6 行共享 `_validate_extension_configs` 供双入口复用、准确抛 `ValueError` 并保留 `problem_mark.name` 与 UTF-8 BOM 容错；盲评 **`2/2` 胜出**（`flipped=false`）。
- **安全边界不可盲删反例（`bottlepy/bottle@4bf4816` `bottle.py:2763-2769` `static_file`）**：`root = os.path.join(os.path.abspath(root), '')` 看似多余尾分隔符，原实现对兄弟目录 `../pub_secret/secret.txt` 返回 `403 Access denied.`；简化为 `os.path.abspath(root)` 后 `startswith` 前缀校验被绕过并越权读出秘密文件。
