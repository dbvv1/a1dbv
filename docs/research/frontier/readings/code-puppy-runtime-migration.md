# Code Puppy → Pax：重写 Agent runtime 时，怎样保住产品和真正的插件消费者

**最有价值的不是宣称删掉22万行，而是把应用自身契约与通用 runtime 分开，然后让真正的消费者决定迁移是否完成。** 公开发布中出现的同名类身份分裂、无声失效的旧 hook、只合入未发布的候选，分别说明单纯改 import、注册成功、测试绿灯并不能接收一次 Agent 改造。

来源：[Pydantic 12-22 团队原文](https://pydantic.dev/articles/pax-harness-1-0)、[重写 PR #1124](https://github.com/mpfaffenberger/code_puppy/pull/1124)、[发布 PR #1127](https://github.com/mpfaffenberger/code_puppy/pull/1127)。一手，2026-12-30 核全文、两个 PR、固定源码与测试。本文另外从官方 PyPI 下载两版 wheel，仅检查哈希、文件内容及元数据（不安装或执行），与 Git 固定 tag 逐文件核对。未重跑测试、模型或远程 sandbox，不推荐迁移到该工具。下面的工程选路待试。

## 1. 先划清什么代码该外移，什么行为不能移丢

Code Puppy 从自己的 agent loop、终端组件、插件、模型及会话实现转为 Pax 的分发包；保留产品自己的命令、数据目录、标识、配置迁移、旧插件兼容与用户体验。PR #1124 11-21 合入；真正初版 1.0.0 11-27 发布，之后逐步跟进 runtime。两个客户端都叫1.0时，它们也不一定使用相同 SDK。

固定公开产物的独立核查结果如下。行数只计算 `code_puppy/` 内所有 `.py` 的物理行（含空行和注释），不是整仓、不含依赖库，不是性能指标。

| 应用发布版本及固定源码 | Python 文件／物理行 | 实际包的 Pax 依赖 |
|---|---:|---|
| [0.0.971](https://github.com/mpfaffenberger/code_puppy/tree/887194dc8809ed2ef9c90578f8b87b99dbade0f4)，旧 runtime | 343／97,239（源码） | 旧版自身实现 |
| [1.0.0](https://github.com/mpfaffenberger/code_puppy/tree/cade019b686a1619840f18dd7b3342c33a8715bb)，11-27 | 35／4,284 | 0.75.0 |
| [1.0.12](https://github.com/mpfaffenberger/code_puppy/tree/b1052c6130fe32864b0b7727ad8dcea2f7883957)，12-23 | 48／6,837 | 1.0.0 |

[PyPI 初版](https://pypi.org/project/code-puppy/1.0.0/#files) wheel SHA-256 `221c6bd07c657bfed8ae2e929ecdfb2f51b63d61c73fecb10ea64e573a9d77c2`；[1.0.12](https://pypi.org/project/code-puppy/1.0.12/#files) wheel SHA-256 `42b6a6cd62326a6bd498ba23a6d18581e2ecbeaa34e7ff21a6d6ad859913ad20`。实下载均匹配发布元数据；包内上述 Python 文件分别35/35、48/48 同对应 tag 字节相等，METADATA 明确精确依赖（后者 `pydantic-ai-pax[all,local]==1.0.0`）。这是包的来源内容核对，不是安装后的完整环境或运行验收，也没有证明供应链来源。Pax0.75本身要求 Harness0.75及 AI Slim2.75，Pax1.0对应 Harness1.0及 Slim2.84；同一产品主版本下依赖能力也会变。

团队文章称移除222,143行、重建3,760行；PR 初始描述约222k删除、8.8k新增，统计范围／时点不同。不能以任何一组推出总系统代码减少或质量改善；公共实现搬到了依赖。最重要的判断是外移后是否还保有旧产品所需行为。源码支持、已发布包、安装并在目标环境运行、用户真正使用不能合成一个绿灯。

## 2. 兼容路径存在，却不是同一个运行对象

重写中 runtime 从 `pydantic-clai2` 改名为 `pydantic-ai-pax`。旧插件依赖老 import 名称，重写候选同时装了旧名别名包。作者在 #1127 报告：同一 Pax 模块文件在两个模块命名下被执行，导致 `Plugin` 类身份不同；真实的旧 Claude Code 插件不被新 runtime 当作同一基类的插件，相关模型无法识别。可导入不等于注册真正成功；共享版本号也不能证明运行对象一致。

实际修订 [former_name.py](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/code_puppy/former_name.py) 将所需旧路径映射至同一模块对象，保留当前模块自己的描述，未知旧路径明确拒绝，不再为所有未来路径提供兼容。[test_former_name](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_former_name.py) 检查实际插件依赖的旧 import 集合；在新解释器里导入真实插件并断言基类、菜单对象与 runtime 相同；重新加载时保留原模块的描述。该窄兼容层移除的条件是消费者不再使用旧名，不是改完主包就删。并非通用推荐自己实现 Python import loader。

重写没有理想的分发层入口时，Code Puppy 把对 Pax 的标识替换集中到一个文件；[distribution contract](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_distribution_contract.py) 除断言目标 symbol 存在，还实例化实际设置/MCP store、检查已经提前绑定名称的真实消费模块仍读取 Code Puppy 的位置。若将来上游提供稳定入口，优先删除这样的私有替换。实际用户使用的入口与运行状态比源代码里的替换结果更重要。

**迁移提示：** 让 Agent 保留旧消费者的真实调用和断言。对涉及 class、注册表、singleton、全局状态的 API 改名/兼容层，先核最终对象身份，再触发一次真正的消费行为；只有名称存在不够。不要为所有函数增加双路径测试，优先仍有真实消费者和对象身份约束之处。

## 3. 旧插件能加载，不等于旧 hook 会执行

初版公开 [callbacks.py](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/code_puppy/callbacks.py) 三组名称的 AST 计数为：15个 supported、55个 accepted（注册但不触发）、7个 removed。到 [1.0.12](https://github.com/mpfaffenberger/code_puppy/blob/b1052c6130fe32864b0b7727ad8dcea2f7883957/code_puppy/callbacks.py) 为16／54／7；不能把旧的15个或计划文档中的22个视为最新版实测数。这里统计源码类别，不是全部 hook 的动态运行。

真实的[旧插件测试](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_legacy_plugins.py) 给了不同层次：

- 触发旧工具事件时，用代表性插件回调验证它收到的调用描述及失败处理；不以注册表里存在函数为成功。
- 一个旧插件可以正常加载，却依赖不会触发的 `stream_event`；测试要求启动通知和管理列表均能明确报出这个缺口。
- 新进程走真实 CLI、使用 test model 和临时旧插件，断言启动、提交提示、开始/结束、关闭的事件序列。这个测试明确不检查整个 turn 的成功，并不是实际完成编码任务的证据。新版新增可触发名称也需独立验证所依赖的行为。

1.0.0 的发布页还承认大部分 README 仍描述旧版；[1.0.12 README](https://github.com/mpfaffenberger/code_puppy/blob/b1052c6130fe32864b0b7727ad8dcea2f7883957/README.md) 仍明示旧 DBOS durable execution 等入口未迁移，不能从通用 SDK 能力表推应用全支持。对旧插件或自动化，若缺真正需要的 trigger，保留旧版或明确停用候选相应路径，而非把兼容层加载视作通关。对普通无插件项目不额外叠回调矩阵。

## 4. 保存了旧状态，不等于新 runtime 已经接管原工作

初版 [迁移测试](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_migrate.py) 在临时旧设置上检查实际新 store，保留旧文件原字节，重跑无变化，已有新用户值不会被覆盖，旧值改变才重核；dry-run 不写，无法转移的模型/设置须报告。避免为迁移顺手改旧数据或当作全量转换。特别是重跑成功也需看实际报告和目标 store，不等于每项都转移。

[旧会话测试](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_legacy_sessions.py) 先在浏览器式目录列可读条目，选择后才实际复制进 SQLite conversation store；再次选择更新同一份而非重复创建。转换去掉旧系统/框架指令与末尾未答工具调用，已完成的调用及其结果保留，报告旧来源，旧工具不再保证存在。[计划](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/docs/upgrade/code_puppy_1_0_rewrite_plan.md) 说明子 Agent 历史未迁。恢复不复现旧执行副作用；新执行器还须读实际工作树、未完成动作、真实允许范围及验证条件，不能以导入消息数替代接手。

## 5. 候选进 main 与真正可发布，是不同状态

11-21 的重写已合入，但作者在11-27 #1127 说明此前发布作业曾被发布 guard 正确阻断。因为候选 runtime 曾引用未发布的源码与错误的稳定版 bump，转正时才固定已发布 Pax0.75.0 并调整版本流程。初始 PR 描述三笔提交各自350/370/371项测试通过，真实伪终端检查了启动；最终合入11笔提交，不能把初始数据当最终全套证明。重写时作者也报告多系统 CI、Windows 测试模型实际写文件、Intel macOS wheels-only 检验，却未完成脚本化真实模型端到端。这些不同验收回答不同问题。[发布 guard 回归](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_release_version_guard.py) 检查未发布源码、过宽的 runtime pin 和合法稳定发布；[实际发布流程回归](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_publish_workflow.py) 则直接从工作流提取版本步、在临时项目用真实 uv 核候选／稳定版 bump 与取值，非只看 stub 参数；写回仍用替身，不真实发布。

**怎样借这类重写：** 先固定仍要保留的应用契约及真实消费端；选一个会遇到的旧扩展、旧配置或旧会话，按真实入口小步接入新 core。原接口/对象/事件/新存储分别验，在目标发布包不是源码树上走独立运行。未完成承诺留可读限制或保留旧产品路线；依赖范围、发布版号、实际发布文件再核。代码大幅变少但维护责任转移后，仍应以真实采用、后续修改成本和失败路径验证是否值得，不为删行数重写稳定应用。无需为已能验收的简单升级套完整迁移流程。

对应：[维护与插件消费契约](../maintenance.md#runtime-distribution-consumer) · [跨工具恢复与真实接收端](../coordination.md#resume-consumer-contract)。
