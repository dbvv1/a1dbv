# Google 编码入口：Antigravity 与 Gemini CLI 迁移维护

<a id="gemini-cli-与-antigravity"></a>
<a id="5-适用场景"></a>

## 30 秒结论

**Google 官方把 Gemini CLI 的新发展重心迁到 Antigravity，先按账号与实际想用的入口分流。** 已存在合法可用的企业/API CLI 工作可继续核实际支持期；不要因为 CLI 仍有下载或旧认证文档就判断个人订阅仍可使用。新入口也不能仅凭模型名判断当前调用、配额、工具或旧工作流的等价性。

<a id="当前最高水平"></a>

<a id="1-基本情况与认证路径分流"></a>

<a id="1-基本情况"></a>

## 1. 先分清认证与工具生命周期

| 用户情况 | 当前应核 |
|---|---|
| 个人 Google AI Pro/Ultra 或旧免费个人 Gemini Code Assist | Google [5-19 公告](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/)明确自 6-18 停止这些个人入口的 Gemini CLI / IDE 扩展请求；从 [Antigravity 官方入口](https://antigravity.google/)核自身实际可用资格、模型及计费 |
| 仍有企业 Code Assist 合同/付费 API Key | [现行 Gemini CLI 首页](https://geminicli.com/)明确在迁移过渡期保留参考访问；合同、API、组织准入和实际选中模型分别核，不承诺通用永久支持 |
| 只需要程序调用 Gemini API，而非 coding agent | 官方首页另指实验性 [Gemini API CLI](https://github.com/google-gemini/gemini-api-cli)；核 API 模型、认证和计费，不等于 Antigravity 的 agent 工作流 |

**官方材料自身有时效冲突。** 旧 [Gemini CLI 认证页（页面标 12-01）](https://geminicli.com/docs/get-started/authentication/)还给个人 Google 账号/Pro/Ultra 的旧步骤；不能用它反证 5-19 停服声明和当前首页的迁移提示。无需尝试非受支持的认证方式。现有企业/API 客户按其真实服务契约处理，这不是说旧工具所有功能停止。原核查范围为官方服务声明及认证文档，未登录任何账号或实跑当前模型，2026-12-30。

<a id="2-geminisettingsjson-实战配置hooks-协议与-mcp-白名单"></a>
<a id="21-七层配置优先级与生产级-settingsjson-模板"></a>
<a id="22-hooks-十一类生命周期事件golden-rule-陷阱与前缀归一化"></a>
<a id="23-mcp-server-信任边界与环境变量净化"></a>

## 2. 迁移到 Antigravity：保留真正需要的旧行为

当前 [官方迁移指南](https://antigravity.google/docs/cli/gcli-migration/)明确以下可影响实作的变化，不保证已导入的所有资产可运行。已有规则、Skill 和工具时才逐项迁移：

| 原来的资产 | 当前入口/边界 | 用真实任务验什么 |
|---|---|---|
| `GEMINI.md`／`AGENTS.md` | 项目规则沿用已有文件；全局 `~/.gemini/GEMINI.md` | 实际读到正确作用域（来源/版本），不要再堆第二份 |
| workspace Skill | `.agents/skills/` 是当前路径；旧 `.gemini/skills/` 项目路径需迁移 | 客户端实际发现、引用内容与结果，不只是文件移动 |
| 全局 Skill | App/CLI/IDE 共用目录 `~/.gemini/config/skills/`；旧 `~/.gemini/skills/` 与 `~/.gemini/antigravity-cli/skills/` 是 CLI 专有入口 | 仅 CLI 可用不等于 App 已加载；无须全局同步所有配方 |
| MCP | 独立 `mcp_config.json`（全局共享或 workspace `.agents/`），远程使用 Streamable HTTP；旧 HTTP+SSE 不直接兼容 | 核当前官方入口、实际服务兼容、已授权工具与固定输入返回 |
| Hooks | 从旧 settings 迁到 `hooks.json`，事件名也改变（BeforeTool→PreToolUse，AfterTool→PostToolUse） | 喂一条已知正常输入与真实应拒绝/失败事件，确认触发与结果；不把 Hook 当沙箱 |
| 无头调用 | `agy -p`/输出格式按当前参考 | 旧自动化消费者实读实际输出、异常状态及恢复，不用 JSON 结构存在替代业务完成 |

当前官方迁移契约2026-12-30核。推荐具体迁移之前仍需真实任务验证，不建议为新品牌改动已有能用的整个工作目录。未执行任何配置、登录或外部操作。

<a id="3-沙箱模式对比geminimd-模块化加载与恢复边界"></a>
<a id="31-沙箱启用与-macos-seatbelt--docker-容器深度对比"></a>
<a id="32-geminimd-三层扫描与-filemd-模块化导入"></a>
<a id="项目核心工程约束"></a>
<a id="33-恢复范围与会话续接"></a>

<a id="3-原生权限上下文和运行环境另核"></a>

## 3. 异地继续：接回原机器，还是让云端独立跑？

**手机和网页是操作入口；要保留哪份工作现场，决定任务在哪里运行。**

| 任务离不开什么 | 选哪个入口，怎么确认选对了 |
|---|---|
| 原机器上已有的 Antigravity 会话、未提交修改、本机工具或 GPU | 用 **Remote Control**，在设备列表选已获准连接的原主机，打开原会话。命令仍在原工作树运行，主机必须开机、在线且不休眠。 |
| 关机后继续，任务只需要获准交给云端的资源 | 新建 **Remote Agent**，选 Remote 项目并关联所需仓库／文件；确认项目名与实际检出的提交。云端不会自动取得本机当前目录或未提交改动。CLI 若提示 `Project Not Found`，会回退到这台机器对应的默认云项目；用 `/projects` 选对再开工。 |

**新云会话不继承本机权限。** 需要人工审核敏感操作时，在 Remote 的权限预设确认 `Request Review`，不要拿 This Computer 的设置作准；官方列出的云端初始预设是 Turbo。合资格的工作账号还需管理员启用 Hosted remote agents；直接关联 GitHub 仓库是个人账号功能，不通过个人账号转交未经授权的工作资料。

来源（first-hand，2027-01-01）：[Google 两种远程方式、资源与权限](https://antigravity.google/docs/remote-agents/#remote-agents-vs-remote-control) · [原主机的 Remote Control](https://antigravity.google/docs/remote-control/)。核官方操作契约，未配对设备或实跑云任务。

<a id="沙箱启用与隔离范围"></a>

旧 Gemini CLI 的 [Sandboxing](https://geminicli.com/docs/cli/sandbox/)与 Antigravity 的 [Terminal sandbox](https://antigravity.google/docs/sandbox/) 是不同宿主契约。目标是核实际文件、联网工具权限和环境，不能把 Plan 或文字说明当 OS 只读。必须确知作用域的工作遵循[权限选路](../decisions/permissions-and-hooks.md)。旧 CLI 多层配置、Hook 脚本及认证命令留在历史版本；避免对新工具直接复制旧默认自动信任或一组未验证规则。

<a id="恢复范围"></a>

### 恢复不是回滚外部动作

Remote Agent 的 CLI 只能恢复云会话，不能用本机会话 ID 接回本机工作；此入口也不支持 `/fork`、`/rewind`。回到正确会话后，核工作树、仍在运行的进程与已产生的外部写入；聊天恢复不会替你回滚它们。结果未知先[对账](../20-codex-long-horizon.md#9-超时后动作究竟发生了吗)，再按[有效接续](../decisions/context-management.md)继续。见上述 Google 文档的 Current limitations 与 Troubleshooting。

<a id="4-无头-json-流水线集成headless-ci--波次调用"></a>

<a id="5-antigravity-迁移逐项验收表"></a>

## 4. 如何判断迁移值得做

Antigravity [官方工程复盘](https://www.antigravity.google/blog/gemini-4-argon-in-google-antigravity)提供从运行 profile 获取反馈的真实实践，旧 [claude-mem #4057](https://github.com/thedotmack/claude-mem/issues/4057)提供配置看似有效却没触发的兼容反例；原核实2026-12-08。对实际需要的编码任务，固定开始代码和保留行为。分别验本机/云实际环境、实际运行输出和后续修改，比较总用量与人工返工，不仅按是否启动最新模型。没有同题质量收益或关键工具不适配时保留已验证的合法路线。

<a id="来源"></a>

## 来源与历史

[Gemini→Antigravity 迁移指南](https://antigravity.google/docs/cli/gcli-migration/) · [迁移服务公告](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/) · [Gemini CLI 当前入口](https://geminicli.com/)。各节原核实日期及2026-12-30新核资料如上。[旧版本的 CLI 配置、Hook、恢复、模型、无头示例与来源](https://github.com/dbvv1/a1dbv/blob/9ecac6ecd7f001879e886213d2d3d841dfbb281f/docs/01-agents/gemini-cli.md)保留供存量维护查历史，不当成 Antigravity 当前配置模板。
