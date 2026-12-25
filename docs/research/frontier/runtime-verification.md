# 真实运行与独立验证

**先想办法让 Agent 自己观察目标结果；测试逻辑正确、视觉与体验符合要求、独立验收通过，是三种不同证据。** 下列采用候选未作本仓对照，外部证据核于 2026-12-25。

## 1. 把应用做成可重现、可探索的状态空间

Addy Osmani 的滑雪游戏能固定随机种子、推进指定时间、从任意位置开始，并可关闭渲染快速自动驾驶；约十秒完成 36 次模拟，找出两个角色只需长按上键即可获胜的漏洞。形式化状态检查发现完成与存档的竞态，浏览器中另行复现。这不是“先安装 TLA+”的理由，而是先降低观察成本。

**怎样照做：** 如果一个界面故障要先手动建十条数据、点击七次才能看到，就先复用或补测试种子/数据夹具及可重复入口。时序问题给受控慢网、时钟或一步步推进状态；逻辑重复走无渲染或普通自动化回归；图像、输入与设备性能回真实环境。验收入口限定在获准测试环境，不能因便利把测试后门暴露到产品环境。

**一手依据：** [Addy 原帖](https://x.com/addyosmani/status/2132737146096353512)（[转载](https://www.techtwitter.com/articles/how-i-use-claude-code-to-build-apps-2132737146096353512)）；[完整精读](../2026-12-25-frontier-practice.md#addy)。相关：[前端浏览器验证](../../23-browser-verification.md)、[实际验证入口](../../decisions/verification.md)。

## 2. 视觉迭代：相同场景、相同视角、真实渲染

Afterlight 的光照与材质修正来自游玩中看到的墙体、庭院及地面问题，而非只看场景文件。固定镜头和曝光、切换 GI 可帮助定位照明差异；真实 4K 渲染与仅 4K 输出显示不是同一件事。固定太阳的烘焙取巧成立于静态日照场景，需要动态昼夜的项目则要重选方式。

**给 Agent 一次短任务：** 指定目标参考图、现有真实画面、相机或可重复导航点，说明不能牺牲的行为；让它自行选实现，使用同机位前后画面、移动时关键效果及实际目标设备帧时间复验。无真实 GPU 时可以完成结构和 CPU 测试，但帧率标未验。两张不同视角、不同曝光的好看图不能证明是技术改进。

**一手依据：** [Afterlight 原文](https://developers.openai.com/blog/building-afterlight-with-astra) · [可玩结果](https://afterlight-piscine-des-ormes.openai.chatgpt.site/) · [完整精读](../2026-12-25-frontier-practice.md#afterlight)。相关：[UI 路径与证据](../../decisions/verification.md)。

## 3. 已知路径回归 vs 未知路径可发现性

Claire 的代码检查成功之后，实际预览部署仍没有被测试；后续两轮浏览器 QA 才找到问题。MIXI 让 Codex 经 MCP 使用物理 Android/iOS，点按能力改善后，发现的卡死点与不熟悉游戏的用户卡点相似。这提供的是两种验收入口，而不是再堆一个测试代理：

- **回归已知路线**：给明确初始状态、URL/已知操作步骤和可观察结果，核功能是否仍可用；最后独立读回保存的状态。
- **可发现性探路**：只给一个陌生用户目标（例如找到修改通知的入口），不提前透露路径，保存其实际尝试、停住的位置和误触。它不是实际用户研究的替代；真实体验判断仍需人参与。

第二层仅在新增流程、重设计或真实用户卡点需要时使用。MCP 是否值得安装取决于宿主能否驱动目标设备、获得实际画面和反馈，而不是市场排名。

**一手依据：** [Claire 复盘](https://www.chatprd.ai/how-i-ai/gpt-6-3-astra-won-me-back-but-i-m-still-reviewing-the-diff)，[MIXI 厂商刊载的客户自报](https://openai.com/business/customer-stories/mixi-codex)（本批 A+）。相关：[验收模板](../../../templates/codex/.agents/skills/verify-completion/SKILL.md)。

## 4. 独立裁判不能共享被测实现的错误

Berkeley 项目三个解法结果一致却共享同一个错误，某值差 12%；后来锁定裁判、让另一个执行者攻击它，并通过植入缺陷校准，发现 72 个中的 71 个。Shopify 使用旧生产实现作参照，Quixote 在计时前先对成熟引擎的查询答案。这三种情况共同指向：**被测实现不能偷偷改变判定规则，判定规则也不能复用同一个错误来源。**

如需确认现有回归能否真抓错，在临时副本运行一条原故障或人为植入一个已知缺陷，再用同一条冻结检查跑修正版。若几个算法都从同一个错误常数取数，增加 Reviewer 人数不会补足独立性；应找独立的规格、真实参考实现或数据。Lydia 的 Stop hook/CI 可以落实已有检查，但要先走一条真实红灯才能确定接线，不能靠配置存在证明成功。

**一手依据：** [Berkeley](https://www.anthropic.com/research/will-claude-discover-dark-matter)、[Shopify](https://shopify.engineering/rust)、[Quixote](https://kenn.io/blog/building-quixote/)、[Lydia](https://claude.dev/blog/rethinking-claude-code-best-practices/)。历史批次：[Berkeley 反例](../2026-12-25-frontier-practice.md#berkeley)。相关：[评测与已知坏版校准](../../22-agent-evaluation.md)。
