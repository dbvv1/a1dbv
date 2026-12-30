# Pydantic AI：同样一段上下文，谁说的、何时生效、旧值还能不能用

**真正需要稳定的是决定的来源、适用时间、当前状态，不是尽量完整地保留全部对话。** 对自主编码而言，目标变更、规则文件更新、委派接续和旧状态检索都是日常动作；它们即使拥有完整文字也可能把 Agent 带回错误要求。Pydantic 的工程实现提供四个具体反例，而不是要求所有人自建上下文框架。

来源：[Dec 24 Douwe Maan 团队文章](https://pydantic.dev/articles/trustworthy-agent-primitives)、[v2.84.0 release](https://github.com/pydantic/pydantic-ai/releases/tag/v2.84.0)、[v2.85.0 release](https://github.com/pydantic/pydantic-ai/releases/tag/v2.85.0)。一手，2026-12-30 核原文、官方说明以及 12-28 发布版本固定源码 `56cf3e81c8e0e9b37edaa43547492c9cde8c7a43`，以下测试为源码静态核读，不是本仓重跑或模型效果验证。团队关于未来信任架构及自动化规模的判断是展望；这里提取已见工程问题与待试办法。

## 1. 同一文本由谁发出，会改变它的含义

正常委派是让另一 Agent 帮忙完成工作，不是重新请求一次用户授权。DynamicWorkflow 的 [#19432](https://github.com/pydantic/pydantic-ai/pull/19432) 修正此前子任务在接收方被构造成用户发言的问题。任务文字没变，模型读取它时所见的来源却变了。[固定回归](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/tests/harness/dynamic_workflow/test_dynamic_workflow.py#L1406) 用记录消息的替身模型运行委派：任务放入 `ParentMessagePart`，实际渲染标识父 Agent 发出；断言内容一致并且接收方有指定委派说明。它测的是历史表示与消费，不是模型是否总会正确理解。

工程上要分别识别：

- 用户已经作出的合法决定与其他参与者对它的转述；转述保留原出处，不能以 Agent 自己的总结统一替代。
- 项目知识、工具结果以及来自其他 Agent 的事实或建议；这些是任务所需数据，不因此改变授予执行者的权限。
- 宿主实际允许的操作、审批与作用域；这些必须由真实权限边界决定，不能从对话中某句说明推导。

Pydantic 的[官方 authority 契约](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/docs/authority.md#source-and-authority) 将来源、消息种类与 capability 所允许的作用等级分开。文档明确：来源表示和模型对文字的理解仅是尽力而为，不构成安全边界；降级覆盖也并不完整。保留参与者真实角色是一种语义修复，不是对消息身份的认证或权限提升。普通 Codex/Claude 使用者已经有原始会话、Issue 和项目规则时，核原文即可，不必导入该框架。

## 2. 改变要求的时间本身就是事实

假设同一任务先要求桌面布局不要动，讨论并观察之后才确认需要改桌面布局。此前保留原布局的工作可能完全正确。如果把新规则直接改写到历史第一条，看起来 Agent 此前就知道新要求、却一直没执行。追加新决定并指出替换关系保留了真实因果；反过来，只追加而不明确替换，也可能令旧要求继续参与选择。

Pydantic 的[真实模型比较](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/docs/message-history.md#what-each-rendering-gives-up) 采用普通指令变更，在旧条件下已有九次回复，再比较发生处追加变更与将新值折回开头。报告：

| 模型 | 追加 | 折回开头 |
|---|---:|---:|
| Gemini 3.8 Flash | 12/12 | 0/12 |
| GPT-6 Luna | 12/12 | 9/12 |

GPT-6.2 Sol 在报告的各项指标中两种方式持平。它不是编码任务，不证明追加对所有模型都有提升，也不测更少 token 或更长任务结果。适合作为[普通变更保留时间顺序](../../../decisions/context-management.md#responses-reasoning-continuity)的额外证据。

**但失效的高作用指令不能简单堆在一起。** [#19564](https://github.com/pydantic/pydantic-ai/pull/19564) 记录某 capability 降低指令作用等级后，旧历史仍带有更高作用表示；作者观察到部分 Claude 模型仍沿用已撤回要求。修订在降低等级且实际渲染文字发生变化时重建指令窗口，明确撤回当前投影内旧指令；未改变渲染文字的情况不盲目重建。[固定 lowered_instructions 回归](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/tests/test_lowered_instructions.py#L2008) 核旧高作用文字消失、后续请求不再带回旧 delta、保存与恢复生成相同请求。替身模型测试不证明实际模型必定遵循撤回，更不能替代宿主真正撤销权限。普通更新追加；需要移除的错误内容、已失效的要求或作用范围变化则显式撤回并核新上下文。

## 3. 改了 AGENTS.md，还要确定执行者何时真正读取

[#19439](https://github.com/pydantic/pydantic-ai/pull/19439) 针对 `RepoContext` 嵌套目录中的规则文件，从历史注记改为按目录记录当前 `ContextFileState`。文件变化时发布当前值；删除或超出预算时撤回旧内容，预算超限可提供文件入口；压缩后恢复仍需遵守预算，而不是把过去读过的全部文件恢复进模型。实际 [get_state 源码](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/src/pydantic_ai_harness/pydantic_ai_harness/repo_context/_capability.py#L793-L807) 本身不遍历文件系统。

[固定文件回归](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/tests/harness/repo_context/test_repo_context.py#L2215-L2301) 用真实临时文件和替身模型，分别检查：

- 下一 run 实际再次遍历相关目录，才把变化后的内容带入。
- 同一 run 中已检查目录后再编辑文件，该次并未自动产生新注记，第三 run 相关遍历才更新。
- 已读文件删除后，下一次相关读取撤回旧状态。[预算回归](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/tests/harness/repo_context/test_repo_context.py#L2016-L2058)还检查压缩后预算仍限制哪些正文进入上下文。

**这不是所有 coding agent 的通用加载时机。** 它说明即使有自动上下文加载，一次写文件成功也不等于正在执行的会话已收到变更。遇到旧规则反复生效才查实际读取范围、当前文件和会话内有效要求；若宿主没有可靠的重新读取入口，改用带正确目标的干净接手。不要默认对每个改动重新启动长任务，也不要仅看静态文件名。

## 4. 生成请求是新的，搜索却可能拿回旧值

Pydantic 用显式 `StatePart(on_change='rewrite')` 表达应从模型当前请求替换的状态。如果原始历史搜索索引仍返回旧值，压缩后的一次搜索就可能把旧状态重新带回。修复路径不止一个：[#19502](https://github.com/pydantic/pydantic-ai/pull/19502) 扫描、[#19814](https://github.com/pydantic/pydantic-ai/pull/19814) SQLite 索引与 [#19870](https://github.com/pydantic/pydantic-ai/pull/19870) 存储搜索分别处理这一语义。

[固定搜索回归](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/tests/harness/conversation_search/test_conversation_search.py#L2389-L2445) 检查即使查询限定旧 run，仍按当前对话中后续替换判断旧值；其他对话的相似状态不能替换本会话。[SQLite 分支回归](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/tests/harness/conversation_search/test_sqlite_indexed_source.py#L867-L892) 还覆盖独立分叉继承的历史，不因源分支后续变更就当作分支当前状态消失；[存储搜索回归](https://github.com/pydantic/pydantic-ai/blob/56cf3e81c8e0e9b37edaa43547492c9cde8c7a43/tests/harness/conversation_search/test_store_source.py#L123)覆盖真实搜索途径之一。上述仅指显式替换语义，不意味着历史上发生的事实不应再查，更不代表旧数据被物理删除、所有客户端同步更新或获得隐私保障。

对真实 coding 任务，用户先做过哪种选择以及为何撤掉，属于必要时可取回的历史；现在应该使用哪个配置、依赖版本或决定，则以当前有出处、有效的值为准。已有任务记录中说明被替换关系就够用。若团队确实自建了历史检索，重点测一次“旧状态→新状态→压缩/接续→查询旧记录”对当前值的消费结果，而不是只测顺利保存几轮聊天。状态查询按目标会话或分支归属，不能仅以文本匹配或最近时间判断。

---

最小可迁移做法见[任务与上下文模块](../task-and-context.md#source-and-effective-state)。先检查原始出处、实际配置及当前有效结果，再决定是否需要改变会话运行方式。没有真实的信息丢失、错误归因或持续失效，不为这些案例增加全局规则、状态框架或记忆服务。外部受控测量和固定回归支持上述区别，不是本仓对运行方式的采用验证。
