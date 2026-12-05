主线：二／三；G1 跨资源一致性、批量生产与第二次修改
改变的建议： 首版与下一次扩展共同决定供应路线：复用形体仍补语义资源，独特内容扩张先确认新增供给； 复用批准源资产，风格与内容身份分别验收并保存可重建环境；跨类别失配反复出现且训练可摊销时才评估 LoRA；新增外观类别先核旧内容补齐范围，再比较既有类别内扩玩法
新证据： 2026-10-20补LPC固定动作覆盖／实际文件差异、Herodom扩装采用与委托链； OpenGFX2完整基线／高规格回退及新版功能供给；固定 ComfyUI／批量脚本、风格解耦论文与商业合同冲突；未生成或验收资产，没有几百件跨 2D／3D 及二改均零手修完成的全链证据；Wildermyth作者rig范围取舍、图层绑定文档及后续装备/变身发行补新类别兼容代价

# WP8：几百件资产怎样持续保持一致

核实时间：2026-10-14（UTC+8）。用于更新[G1总览](../../domains/game-dev/03-generative-ai-in-games.md)的跨资源建议；接续[WP2](2026-10-14-game-wp2-2d-assets.md)与[WP3](2026-10-14-game-wp3-3d-assets.md)。证据区分：官方接口／源码／作者报告；论文及本轮机制推导；采用建议。全部效果数字是作者报告，不是本仓复测。

## 1. 改变的具体建议

**✅ 先统一可复用的源，再批量生成缺口。** 同风格资产包、参数化材质、同一角色骨架与可修改图层优先；已经有3D道具时，其背包图标优先从同一模型渲染，避免另生成一张“像它”的图。固定参考分别承担风格、身份和结构约束；换色／文字／状态角标改参数或图层，换形体才重新生成。统一调色能约束色域，不能统一轮廓比例、透视、装备用途或动作。

**🧪 生成先用WP2已核许可的原生参考编辑，跨类别反复漂移且训练源与摊销成立时再评LoRA。** 不把“几百件”当自动训练理由，也不要求几百件同一seed。ComfyUI复用既有工作流，保存执行JSON、参考及权重哈希、节点/依赖版本和已采用输出；新模型先与旧资产混排核对，不能原地更新整套。代码里的seed生成的是噪声，跨版本／硬件不保证同结果。

**验收要同时问“属于同一个世界”和“仍是正确的东西”。** 同调色板但武器变形、攻击帧失去预警、门把手位置改变，都不算一致；CLIP/DINO或VLM用于异常筛查，不能单独放行。静态像素道具和简单刚体较容易缩小问题，逐帧角色与变形角色仍须分别检查动作、背面和接触。**局限：本轮未找到足以证明几百件跨2D/3D资产及第二次修改均零手修完成的公开全链证据。**

以上结论采用已有资产源、工作流及版本控制即可实现；不要求建立新的风格管理系统。

## 2. 三档采用判断及替代关系

这里的“质量优先”是零人工美术修补条件下的交付优先级，不是审美盲测冠军。

|档位|采用／改造／不用|适用、代价与撤回条件|
|---|---|---|
|质量优先|✅ 采用覆盖玩法的成熟同风格源资产；🧪 图像缺口沿WP2保源／保图层；仅栅格才用固定snapshot的Sunburst／Flare同题比较，多参考按身份／风格／结构分工；3D沿WP3的同体系基型/道具分支|以局部替换避免全套重生。模型擅长单张精改不代表整套跨模态一致；重复串改结构时退回同包/分件/缩范围，不以手绘兜底|
|性价比优先|✅ 同一源资产的颜色、材质、比例和布局变体；🧪 无alpha图像缺口沿WP2 Nano Banana2.1付费API|变体数量不等于需要模型调用次数；有现成3D则批量渲染图标。原生编辑足够时不支付训练、部署与新许可链维护成本|
|本地／免费|✅ 许可清楚的成套资源与已有程序化表示；🧪 ComfyUI加WP2已核klein4B／Qwen指定版本，用原生参考；LoRA按条件评估|本地免模型许可费不等于免GPU/筛选/升级成本。⛔ 不默认新建SDXL+多adapter堆栈，也不以免费9B/dev或DreamStyle3D替代已清权版本|

这取代“给所有资产加同一个风格prompt、统一seed、最后减色即可”的默认路线，也取代“数量过100就训练LoRA”的经验阈值。若未来某个许可清楚的模型给出跨类别、不同方向、第二次修改和所有拒绝样本的可靠产物证据，可升级生成比重；原生多参考通过时，旧adapter链自然退出，而不是继续为了流程完整而叠加。

## 3. 风格、身份与结构不是同一约束

### 3.1 风格参考过强会复制不该复制的内容

[StyleAligned论文项目页](https://style-aligned-gen.github.io/)使用共享attention而非训练，让不同主题借参考图的视觉统计。固定[google/style-aligned@2faf0af7cf89a00e334d2304ef9f43d34baa0efd/sa_handler.py](https://github.com/google/style-aligned/blob/2faf0af7cf89a00e334d2304ef9f43d34baa0efd/sa_handler.py)能看到参考特征扩展、AdaIN及key/value拼接；它不是把多张图独立扔进同一个队列。参考/批组织是算法条件的一部分。官方仓库2025-03-03归档，最后提交2023-12-11，不能当2026新模型通用节点。

[Only-Style v1](https://arxiv.org/html/2506.09916v1) §7.2直接反驳“整套DINO越高越好”：同一物体在不同风格中的相似度也很高，复制参考物体可提高所谓风格一致性分数。其§8指出泄漏定位可能把真实风格特征误判为内容，二分搜索还增加计算量。采用其反证与评估思路，👀保留研究，不建议为单人项目直接加一套自动纠偏系统。

**2026-09-18 SafeStyle**进一步区分纹理主导与几何主导风格，采用冻结SDXL+InstantStyle和校准集控制参考残差。作者用50参考×20主题及24参考×10语义不相关主题测试；其0.8%“泄漏”是CLIP语义差值阈值，不是游戏资产缺陷率，更不是99.2%可发售。论文说明局部笔触与折纸等结构风格需要不同空间尺度。[一手／研究：[v1全文§2–3](https://arxiv.org/html/2609.21242v1)]

**改变建议**：不能仅凭同主题宝石测试风格LoRA，再推断人物、门、UI边框和VFX也可靠。至少用本游戏中语义不同的类别检验：宝石参考不能把棱角/镶座复制到药瓶；木屋风格不能让所有怪物长窗户。这是后续样本选择建议，不是已运行测试。

### 3.2 跨模态的颜色统一，不等于结构语义统一

- 图标、3D道具、拾取提示可共享“该物品是什么”的已批准源；已有3D时，渲染图标保持同一轮廓与零件来源，比另做图生图少一层身份猜测。最终小尺寸可读性仍需筛选，复杂3D缩成小图标未必清楚。
- LUT、调色板与材质色可统一颜色；它们不会改变长剑的剑柄长度、角色头身比例、模块门高、武器挂点、UI图标所示装备和实际装备是否一致。全局调色还可能让敌我/稀有度/危险提示趋同，不能为了“协调”消灭功能差异。
- 2D背景的烘焙光向与3D动态光照是不同机制。采用固定镜头、固定光向时更容易协调；可旋转镜头、昼夜变化、可破坏结构和可穿戴装备增加必须稳定的状态。共享渲染材质可减少表面差异，不能把独立生成的拓扑变成同一设计语言。
- 跨音画也不能用“同主题prompt”替代功能一致：受击音、预警特效、攻击命中与动画事件须对应同一个玩法状态，节奏/语义由游戏数据决定；具体音色与响度标准留WP6，不从图像研究推导音频质量。

### 3.3 最新原生3D风格模型仍不满足免费商用默认

**DreamStyle3D（2026-07-27）**在TRELLIS基础上分开注入content/style，使用约15K三元组；作者评估100个test样本与10个细节样本，报告约10秒推理。论文的图像嵌入/渲染相似度没有证明挂点、UV身份、蒙皮或游戏中二次改稿。[一手／研究：[论文§4–5](https://arxiv.org/html/2607.24721v1)]

固定[ab4161d2bc8101cfd97cfaa2f7ef1de863659ef6](https://github.com/HVision-NKU/DreamStyle3D/blob/ab4161d2bc8101cfd97cfaa2f7ef1de863659ef6/README.md)（2026-07-31）已给训练/推理和权重入口，数据集仍TODO；其原创代码/修改为**CC BY-NC4.0**，TRELLIS派生部分保MIT，各组件另许。**⛔ 商业生产默认不用；👀研究机制。** 不能因“建立在MIT模型上”跳过自己的非商业条款，也不能把论文CC BY4.0当代码许可。

## 4. 商业工作流：机制有价值，但不能照宣传补足契约

采用顺序：先按本节选原生编辑或训练，再到[§11](#11-阶段-f-动态资格补核)核对应功能与权利，按[§5](#5-comfyui保存配方不把seed当成资产身份)保留源与环境，最后用[§9](#9-几百件的验证与第二次修改利用已有工具即可)验新旧整组。AI可整理来源与版本；风格适配、权利疑点和视觉接收由人决定。

### 4.1 原生编辑正在替代旧专用拼装

Scenario[统一服装工作流](https://help.scenario.com/articles/6412500128-generate-highly-consistent-outfits)2026-04-09已建议改用较新的原生编辑模型；[turnaround指南](https://help.scenario.com/articles/1419523552-generate-character-turnarounds)明确区分character model和style model，后者不保证姿态变动后的定义性特征。本文借机制，具体基础模型按WP2更近期版本与WP1许可，不把4月文档型号当10月首选。

当前[Telestyle V2说明](https://help.scenario.com/articles/1130710563-telestyle-v2-style-transfer-the-essentials)将其定位为全局改风格，承认细节会变化，style strength太大可能压过主体，输出至1024。🧪 可作一组概念图/背景的统一外观候选；⛔ 不用来承诺精准局部改稿、像素动画逐帧无漂移或UI结构锁定。

### 4.2 平台式训练的迁移风险必须前置

**👀 Scenario只列有条件研究候选；先分清输出商用、训练功能、模型迁移和数据使用四件事。** 动态条款与套餐集中在[§11](#11-阶段-f-动态资格补核)。付费能商用不代表能训练，能训练也不代表能带走权重；以迁回本地或未发布素材不训练为采购前提时，先取得具体套餐／模型的书面确认。

训练源权利与地区仍按WP1核查。单人几百件离线资产未必需要协作平台；它节省编排／筛选管理成本，不消除重生成。保存批准输出与源图，不依赖订阅持续存在。

## 5. ComfyUI：保存配方，不把seed当成资产身份

### 5.1 固定源码能确定seed做了什么

沿WP1固定[ComfyUI@8010b48d2c1be986613f8e8c761527d205bd756f/comfy/sample.py](https://github.com/Comfy-Org/ComfyUI/blob/8010b48d2c1be986613f8e8c761527d205bd756f/comfy/sample.py)：`prepare_noise`用`torch.manual_seed(seed)`，按latent shape生成CPU噪声，存在`noise_inds`时按索引取随机序列；采样另接模型、条件、sampler、scheduler、steps、cfg、denoise。换尺寸、批位置、条件或模型，seed没有“保持风格/身份”的语义。

[PyTorch可复现说明](https://docs.pytorch.org/docs/2.14/notes/randomness.html)明确不保证跨release/commit/platform或CPU/GPU同seed重现；确定性算法可能更慢。因此保存已采用二进制输出是恢复旧资产的可靠起点，重新生成是获得候选新版本，不能用后者代替备份。

### 5.2 PNG里有workflow，不等于环境已保存

[官方metadata说明](https://docs.comfy.org/development/api-development/workflow-metadata)分`workflow`画布与`prompt`执行表示；文件可能仅含一个字段。元数据不含模型文件、输入资产或custom node包，重编码可丢失，且不是签名。

**✅ 采用既有ComfyUI工作流，最小补足现有资产来源记录：**保存画布JSON和实际API执行JSON，固定ComfyUI/custom nodes提交、依赖版本、模型/VAE/编码器/LoRA的文件哈希与权利、参考图和mask哈希、分辨率/裁切/采样参数/seed/批索引、已采用输出及程序后处理版本。只存文件名或在线模型别名不足以排除同名替换。记录硬件/precision/attention backend有利定位漂移，不承诺完整位级复现。

以稳定资产ID继续引用批准版本，候选在旁路生成；若只改5件的颜色，不让prompt/LoRA升级顺带重生其余295件。主干内容冻结不妨碍对新模型做小批并排评估，通过后才为受影响资产换版本。现有文件、来源清单、版本控制和ComfyUI本身就能做，不需新框架。

### 5.3 9月底商业部署已提供环境版本，但有持续成本

[Comfy官方API说明](https://support.comfy.org/articles/2703236295-comfy-api-deploy-your-comfyui-workflow-as-an-api)（检索显示2026-09-29更新）已支持不可变Build，把节点、模型、Python依赖和ComfyUI版本打包；调用需API格式而非普通画布JSON。

👀 只有现有批量工作确实需要托管GPU时再评：付费计划外另计GPU启动/暖机时间与存储，最小worker>0即使空闲也收费；新release会产生新部署，旧部署不会自动停；停止GPU后存储仍可能收费。输入/输出24小时后删除。不可变环境只解决执行环境变化，不自动解决模型输出的语义一致性或模型输入权利。

此处只研究部署机制，未核完整托管条款，不把它作为本轮已清权默认服务，不创建账户、不部署、不安装。

## 6. 批量生产真实反例：第二次修改会被“可恢复”静默跳过

新核固定[bensblueprints/lora-training-pipeline@2545bfb7e2b5c3e17fed81628859287c91bd70d2](https://github.com/bensblueprints/lora-training-pipeline/tree/2545bfb7e2b5c3e17fed81628859287c91bd70d2)（2026-08-16）。这是开发者公开代码/工作记录，不是本仓运行，也未独立核到14款游戏发行及1740张全部完成。以下拒绝将标题的production-ready当结果。

### 6.1 标题里的规模不能当成已完成规模

[README](https://github.com/bensblueprints/lora-training-pipeline/blob/2545bfb7e2b5c3e17fed81628859287c91bd70d2/README.md)写87角色×20图、约15小时生成；但Krea2 LoRA训练段明确**尚未测试**，45–60分钟/角色及65–87小时整体不能当已完成测量。作者另报告全身参考的人脸相似度与头身比例折衷，且限制手、头发变化。 这支持“批量需要裁剪任务并控制成本”，不支持“已零手修解决87个完整游戏角色”。

### 6.2 resume不是第二次修改正确性

[batch_comfy.py](https://github.com/bensblueprints/lora-training-pipeline/blob/2545bfb7e2b5c3e17fed81628859287c91bd70d2/scripts/batch_comfy.py)按PNG数≥20跳过整个角色，逐文件存在即跳过；fullbody参考也仅在不存在时重新合成，没有比较参考/提示词/参数哈希。

**本轮静态推导的反例**：第二次换衣或换参考脸，若保留原路径，脚本可能不重新生成；删部分文件后重跑，又可能混入新旧条件。它能接续被打断的同一批工作，却未证明已满足变更需求。这直接改变建议：缓存命中必须依赖输入与配置身份，不能只依赖文件存在；现有脚本加受影响项的明确失效就够，不要扩成资产平台。

### 6.3 “双重AI QA”仍有放行漏洞

- [arcface_verify.py](https://github.com/bensblueprints/lora-training-pipeline/blob/2545bfb7e2b5c3e17fed81628859287c91bd70d2/scripts/arcface_verify.py)排除相似度矩阵对角线，但无脸样本被跳过，多脸只告警后选最大脸；最终`passed`仅来自剩余embedding阈值，报告的images数量仍来自输入列表。 因此至少两张留下来的脸足够相似时，含漏检/多脸的整套仍可能PASS；不能把PASS读成20张全都通过。
- [qc_lora.py](https://github.com/bensblueprints/lora-training-pipeline/blob/2545bfb7e2b5c3e17fed81628859287c91bd70d2/scripts/qc_lora.py)若VLM响应JSON解析失败，直接构造`usable=true`；已在报告的文件名不再审，即使像素已改；单张输入也没有整套母版对照。 错误/未审必须保留为未知，修改后使旧QA失效；不能自动吞错为好图。

该仓库tree未见LICENSE，且引用FLUX dev、gated Krea与InsightFace权重，本轮不复用代码或推荐安装商业生产。可以引用公开源码解释故障机制，不从“GitHub公开”推导许可。

### 6.4 与已知真实游戏反例合并，不重复冒充新实测

WP2已核的153次精灵动画复盘、To the Abyss作者逐像素修补，表明统一配色/裁边后仍存在动作和轮廓成本；WP3的角色案例显示绑定/运行时映射需单独定位。WP8继承它们作为边界，不再把同一材料算成新实验。[研究：见[WP2](2026-10-14-game-wp2-2d-assets.md)与[WP3](2026-10-14-game-wp3-3d-assets.md)]

## 7. LoRA何时值得，为什么“几百件”不是答案

**✅ 先区分资产数量与生成的独立视觉决策。** 300件中若250件只是颜色/材质/尺寸变体，训练和生成全部300件通常增加维护面；20个角色若要多方向、多动作和换装，任务反而远大于300张静态图。例：20角色×8方向×6动作×8帧=7680帧，只是规模算例，不是必须按此规格制作。

[BFL当前klein风格训练示例](https://docs.bfl.ai/flux_2/flux2_klein_training_example)用27张、base-9B；作者指出该风格1500步较合适，继续训练变得过写实，推理步骤也须配合。它证明“多训更统一”不是单调改善；示例不是4B效果、且9B的商业权利不能沿4B的Apache推导。

**只有以下都成立才🧪评LoRA**：

1. 原生参考在实际资产家族中反复失败，错误是绘制风格漂移，而不是缺背面、关节、轮廓或玩法语义；后者不能期待训练一层风格适配器消失
2. 已有权利清楚且无须手画补齐的代表性源图；风格数据包含不同物体类别，角色身份数据包含必要视图，拒绝图不自动回灌
3. 本模型的训练费用、数据筛选、候选checkpoint评估、与身份/结构条件组合测试及未来换底模成本可以摊销
4. 在未入训练的类别/姿势、已采用旧资产和第二次修改上仍通过；训练集重现好看不是泛化通过

风格LoRA和身份LoRA可概念分工，但叠加权重不是独立开关，不保证不干扰；新身份/风格加入后，应与旧资产混排重看，而不是只看新生成批次内部整齐。公开研究支持内容与风格纠缠，但本轮未给出可跨模型采用的权重或训练步数配方。

成本用“一个被采用且完成第二次修改的资产”的总成本：数据准备+训练/托管+全部生成/拒绝+后处理+验证+迁移维护。LoRA相对原生编辑的盈亏由节省的重试与主动工时决定，接受率未知时不算精确盈亏数量；训练许可/模型许可也应计入，不把GPU免费额度当长期成本。

## 8. 哪些风格对单人程序更可行，限制什么玩法

|风格／表示|较可行的条件|程序能补什么|不能靠简化修复；相应玩法限制|
|---|---|---|---|
|静态像素道具、卡牌图标|固定视角、最终尺寸较小且轮廓有区分；已配套瓦片规则|共同像素网格、palette映射、padding、锚点、边缘检查|减色不能创造正确剪影或图块接口；过小尺寸不适合依赖细微装备区别/写实表情|
|像素逐帧角色|已有完整成套动作，或极少方向/动作且允许筛选重生|共同画布、帧序/时序、播放事件与规则检查|不能由静态成功推出动作连续；高精度格斗、复杂换装、多向旋转成倍放大需求，零手修失败则换成套资源/缩动作|
|扁平矢量／几何UI|原生控件、语义分件、少量轮廓与字体|尺寸/主题/文字/状态批量改；真实SVG部件可重用|追踪位图成SVG不产生语义部件；细腻手绘叙事不是无代价保持|
|低模／toon刚体|同一模块比例、共用材质、静态或明确分件物体|尺寸、颜色、摆放、LOD/碰撞代理与渲染条件|减面不能修孔洞/门轴/轮廓；需要极近景材质或复杂可破坏结构时不一定便宜|
|低模／toon变形角色|同一已验证骨架、拓扑与服装体系|参数、材质、动作重用/重定向及挂点|toon/低面数不会自动消除膝肘折叠、蒙皮/表情错误；动态换装和近景表演仍昂贵|
|固定视角绘本／预渲染环境|背景与交互物分层，少量视点、照明不频繁变|图层合成、固定镜头、屏幕坐标对齐|镜头自由旋转、动态灯光、打开门/拾物会暴露隐藏结构；不能从美图整体生成物推成可交互世界|

不要为了适应模型先拍脑袋定“像素最省”。先问玩法能否接受固定镜头、简化角色、刚体移动、较少换装；用户真正需要的动作/交互不能满足时，风格方案就是不适用。

## 9. 几百件的验证与第二次修改：利用已有工具即可

**所有入库件检查机械规格，成套比较包含旧件与新件，语义门槛由玩法明确。** 不以单张漂亮、文件存在、相似度或模型自评覆盖所有维度。

- 批量可确定检查：格式、尺寸、alpha/bounds、锚点、palette偏离、材质槽/纹理规格、面数/包体；先按资源类型划分，不用同一阈值评UI和粒子
- 成套看实际尺寸/最终渲染：把代表性旧道具、刚加道具、人物、背景、UI/VFX同时呈现；一致性包含前景/背景区分，不能全做成同样高对比
- 多资产负例：不同功能但外观相近的钥匙/药瓶；同一装备在图标与角色身上；3D转背面/换光；角色连续帧/动作切换；风格参考与目标主题语义不相干
- 二次修改：只换某阵营颜色时，对应图标/材质/UI/VFX一致更新且轮廓不变；改武器长度时重新验轮廓/持握/碰撞而非仅检查颜色；未变资产直接保留已批准文件
- 换底模、LoRA、节点、裁切、导入或shader后，重新验证受影响旧件与新增件；缓存/QA结果必须跟实际输入版本对应。已有清单/脚本补哈希失效即可，不造新的总控系统

程序员仍需决定风格是否适合玩法并筛选视觉结果；“无人美术手修”不等于“不需人判断”。无法靠参数、重生、脚本或现成源解决的必要缺陷，应判该路线失败，不把待绘制mask、手修关节藏进后处理。

## 10. 授权增量与后续窄验证

本轮正式建议仅使用WP1已有的图像模型、ComfyUI本地与WP3具体资产包，不新增已清权的生成服务。以下研究候选不可悄悄升级为默认推荐；若总览保留其名称，可在WP1增加两条明确的限制记录。

|精确候选|代码／权重|输出与生产条件|WP1应如何记录|
|---|---|---|---|
|Scenario自助服务|动态资格与合同冲突统一见[§11](#11-阶段-f-动态资格补核)|付费输出、训练功能、模型迁移、数据使用分别核，不合并放行|👀有条件研究候选；具体模型／地区／套餐不得相互外推|
|DreamStyle3D|固定许可与机制见[§3.3](#33-最新原生3d风格模型仍不满足免费商用默认)|权重及依赖未完成全链核查，未取得商业运行许可|⛔默认商业生产暂缓；论文许可不能替代代码／产物清权|

其他只研究不推荐：StyleAligned `2faf0af`代码Apache2、旧SDXL适配且已归档；NightTale仓库`2545bfb`未见代码LICENSE，不复制安装，第三方模型权利未核；SafeStyle/Only-Style仅借反证，不采用其完整运行依赖；Comfy API托管为独立合同，不能从ComfyUI的GPL推导。无需为了充实名单强行把这些研究方法列为商用资产供应商。

当前材料已足以修改建议，不需现在安装或跑模型。后续若获准验证，按[§9](#9-几百件的验证与第二次修改利用已有工具即可)选本游戏的2D／刚体样本，对照“复用源+原生参考”及仅当必要的LoRA；保存所有拒绝件和usage/主动工时。动画与变形角色另验，不能与静态合并成一个通过率。

### 本轮实际范围

 已核一手论文／网页、固定 SHA、批量脚本缓存／QA 流与商业合同；未执行上游脚本、生成／训练、目标像素或发行验收。

 历史初稿：`check_repo.py` 165 文件、UTF-8／LF／空白检查通过。后续整合完成离线 14 阶段、61 处标题引用与 `git diff --check`；独立复核无阻塞，采样记录补 seed／批索引。仅仓库检查，非外链、模型、引擎或 hosted CI。

## 11. 阶段 F 动态资格补核

2026-10-14 重读 Scenario 公开价格与合同正文；下次建议 2026-11-14 或上传、训练、采购前复核，不是自动监控。固定历史 SHA 与论文实验不在本次复算范围。

| 动态事实 | 本次核实与一手来源 | 对采用的影响 |
|---|---|---|
| 训练套餐与计量 | [pricing](https://www.scenario.com/pricing)将 custom model training 列在 Pro，将 custom editing model training 列在 Max；Starter 未列训练。[Terms §3.2](https://www.scenario.com/terms-and-conditions)明确训练另消耗 credits | 风格训练先核 Pro 或更高套餐资格，编辑模型训练另核 Max；付费商用资格不等于训练功能。价格沿 WP5，本次未操作月／年付切换，不新增确定月付报价 |
| 输出与商业生产 | [Terms §4.3](https://www.scenario.com/terms-and-conditions)一般允许合规生成资产商用；[pricing](https://www.scenario.com/pricing)限免费输出为个人／评估，而[FAQ](https://help.scenario.com/articles/1129045411-frequently-asked-questions-faq)笼统称可商用 | 不以免费计划商业生产；训练源权利及出口管制仍逐项核查 |
| 模型迁移 | FAQ称LoRA可导出；Terms §4.4限定Custom Models所有权在平台内行使，并限制提取／下载底层权重；§5.2另限制用输出重训竞争模型 | 导出品牌模型不等于取得底模；依赖迁回本地时，先取得具体模型的书面确认 |
| 自助数据 | 同一[Terms §4.6](https://www.scenario.com/terms-and-conditions)允许自助内容用于改进服务／AI；pricing声称数据不用于训练 | 未解决的合同冲突保留，不把Enterprise承诺外推自助套餐；敏感素材不据宣传上传 |
| 额度与退出 | FAQ说明训练／生成按模型及规格消耗CU，月度不滚存；免费账户资料30天后进入删除流程 | 采购计入重生成，退出前保存已批准输出与源图，不靠继续订阅保存资产 |

上述FAQ／合同／pricing冲突首读于2026-10-13，训练资格及迁移／数据条款于2026-10-14重读；本次只是合并维护位置，没有刷新核实日期。直接合同依据包含[§4/5/9/13/16](https://www.scenario.com/terms-and-conditions)，这是资料核查，不是法律保证。

本次未登录核账户权益、接受协议、上传训练素材、下载模型、训练或生成。没有用公开套餐表代替实际合同清权。

## 类别扩展补研：新类别不只增加一件资产

核实：2026-10-19（UTC+8）。**二改想增加玩法差异，先问它是否真的需要新的外观承载类别；若需要，计入已积累内容对它的支持义务，不只估新角色的首件制作。** 职业只改变规则时不凭名称推定新rig；需要新体型／表现身份时，则比较旧装备、变身、姿态能否继续配套，与在现有类别内增加能力／装备两条路线。

**同作的需求与明确未选路线。** [2019-06-22开发者访谈第8问](https://turnbasedlovers.com/10-turns-interview/with-wildermyth-developer/)回应扩职业要求：Nate决定首发保留三职业，以能力、主题和装备支持不同构筑；Annie报告每职业男女rig合计需超过700件美术，且随着肢体变身与配件增加还会增长，因此优先给现有rig增内容。这里是作者当年的工作量判断，不是通用资产公式；没有证据说第四职业已做出后又回滚，也不能把拒绝治疗职业的叙事理由一并改写为美术成本。

**补齐范围来自绑定方式，不能盲乘全部资产。** 官方域名Wiki的[Image layers](https://wildermyth.com/wiki/Image_layers#File_Names_and_Rigs)说明，身体层按rig选择图像，包含肢体、护甲、配件及替换躯干／肢体；要支持哪个rig就需相应图。基础游戏三职业的男女外形共六rig。但同页持物层可用`rigGeneral`，按挂点、缩放等复用，不能说所有旧图都必须逐rig重画。 对其他项目只能借“核实际绑定分类”的办法，不照搬其图层数量、分辨率或成本。

**既有类别内扩展确有后续产物，不止是一句计划。** [2023-05-04开发者发布说明](https://wildermyth.itch.io/wildermyth/devlog/526200/wildermyth-armors-and-skins-is-available-now)实际发布36套新服装，带新的数值与机制，并加42种变身皮肤；1.13+476补丁另增通用配件图且修复部分装备层叠显示。这说明旧类别内可以增加玩法／表现，也仍有兼容维护。它不是2019决定直接造成该DLC的因果证明，更不是对新增职业方案的工时或体验胜出测量。

| 第二次需求 | 先比较的生产路线 | 代价与撤回 |
|---|---|---|
| 要更多构筑／能力，现有外观身份仍能表达 | 现有类别内扩能力、装备或变身；区分可共用图与rig专用部分 | 新变身仍可能要求逐类别制作／遮挡修正；不能把“复用骨架”当零内容成本 |
| 核心玩法必须新增体型、职业轮廓或动作体系 | 先确定继续支持的旧内容集合，再选覆盖它的合法成套源／程序方案 | 兼容支持不必无限制；需要手绘／摆姿才能完成的必要组合不满足本基准，改范围或换来源 |
| 只是规则或数值分组改变 | 优先复用现有外观体系，只有辨识需求成立才新增承载类别 | 若玩家无法辨识必要差异，补清楚的表现，不能为省资源保留误导外观 |

**质量目标与边界。** 增加玩家可感知的身份／玩法差异，同时让旧内容仍按承诺可用；不以类别越少越好，也不要求每种旧物都无条件兼容新类别。变更后按本文既有成套混排与二改检查，核装备、变身和姿态组合的遮挡／身份，不只看新角色裸模。 原作是专业人工美术生产，未获游戏商业资产复用许可，本轮未下载资产、未运行游戏／引擎／模型；不存在已验证的AI自动补齐、零手修、成本下降或玩家收益结论。这里补的是做新类别之前的范围选择，不把模块化表示当完整资源供应。

## 完整供给不等于高规格覆盖：OpenGFX2的二改选择

核实：2026-10-20（UTC+8）。本节改变03§1.7的采购／生产范围选择：**先判断目标版本能否完整运行，再判断每类资源是否达到所需倍率；字体与界面放大不自动要求整个世界高清化。** 这是同一游戏的既成资产采用与供给演进，不是跨2D／3D任意二改的零人工创作证明。

### 同作品的需求、替代和实际采用

- **原供给与新需求冲突。** [OpenTTD 15.0-RC1官方公告，2025-12-08](https://www.openttd.org/news/2025/12/08/openttd-15-0-rc1)说明部分15版新功能使旧OpenGFX出现缺失sprite，建议换仍更新的OpenGFX2。换供给的原因是目标版本需要新图，不是“新版必然更好看”。
- **完整与高清分开承诺。** 固定[OpenGFX2 0.8.1／013cbc9e700c796af001a381a2d93592d49146ac README](https://github.com/OpenTTD/OpenGFX2/blob/013cbc9e700c796af001a381a2d93592d49146ac/README.md)将Classic列为完整可用，High Def仍缺不少车辆、房屋高倍率资源。其[CHANGELOG](https://github.com/OpenTTD/OpenGFX2/blob/013cbc9e700c796af001a381a2d93592d49146ac/CHANGELOG.md)记v0.1的HD以8bpp／1x补缺；v0.2还修过影响游戏的白框缺图。因此“完整”不是零缺陷认证，“有回退能运行”也不是全套4x达标。
- **第二版不只换画风。** 同一changelog的v0.5以TTF生成2x／4x精灵字体，并扩界面倍率；v0.8补桥面、字体城市标识和徽章菜单等新功能图形。需求变化分别落到界面源与新功能所需件，不能用一个“全包升级”掩盖两类不同工作。
- **确有分发，不只是仓库截图。** [BaNaNaS的Classic 0.8.1记录](https://bananas.openttd.org/package/base-graphics/6f676678/2025-12-15T23%3A09%3A31%2B00%3A00)列2025-12-15可在游戏内获取；[Steam官方讨论#13](https://steamcommunity.com/app/1536610/eventcomments/691995022453831569/)中标记developer的2TallTyler于12月19日确认Steam默认交付Classic，同时指导不适应新视觉的玩家切回OpenGFX。个别玩家不适与开发者回退说明不是新版普遍更差的测评，也不是该玩家已成功回退的回执。
- **反例防止永久淘汰旧供给。** [OpenGFX发行目录](https://bananas.openttd.org/package/base-graphics/4f474658)又列2026-01-04的8.0可获取；不能把2025年缺图公告写成旧包今天停更或永远不可用。是否继续用旧包，仍按实际游戏版本及所需功能核，不凭名称新旧决定。

### 为何仅改善界面可以不选全场景HD

同一固定SHA的[makefile](https://github.com/OpenTTD/OpenGFX2/blob/013cbc9e700c796af001a381a2d93592d49146ac/makefile)让Classic依赖graphics_1、HD依赖graphics_4；[generate_graphics.py](https://github.com/OpenTTD/OpenGFX2/blob/013cbc9e700c796af001a381a2d93592d49146ac/graphics/generate_graphics.py)中世界类别经过max_scale过滤，字体仍按1／2／4、图标按1／2／4及climates、光标按1／2处理。这支持“界面与世界倍率可分开生产”，不保证每个图标已齐全或实际屏幕必然更清楚。若只需更大字体／操作图标，应先用已有完整基线的界面能力，而非为了UI接受车辆／建筑高倍率缺口。

| 可行路线 | 目标提升与代价 | 撤回条件 |
|---|---|---|
| 已有完整基线＋界面倍率 | 先保玩法所需件齐全，局部改善界面；仍需核目标版本新图及实际字形／辨识 | 必要新功能缺件，或界面仍不可读，换可覆盖的供给而非无限手修 |
| 高规格版＋低规格回退 | 已有高清类别先受益，不用等待全套重绘；接受混合细节、还要混排检查 | 近看车辆／房屋本是核心需求，或回退暴露严重风格／辨识差异，则换供给或缩目标 |
| 留旧包／缩小表现目标 | 避免不需要的视觉迁移；先核旧版已补哪些新功能 | 原玩法必需新件仍缺，不能只因怀旧或有回退按钮就继续使用 |

采用预编译包不要求使用者逐图绘制；自行扩源则仍需资产作者供给与维护。README明确大量重绘，生成脚本不能据此被描述为自动创造全部原画。makefile还会对外部字体仓库执行git pull，只有OpenGFX2这个SHA不足以承诺重建同一二进制。此处只读机制，没有运行该构建或安装依赖。

**许可与缺口。** [项目官方许可说明](https://www.openttd.org/content-creators)将OpenGFX／OpenGFX2基础图形包列为GPLv2，并强调数据再分发仍受相应许可约束；BaNaNaS的Custom字段不是CC0或免义务标记。本例比较同游戏内采用，不径直批准把图形抽进闭源新游戏。未下载游戏资产、未试听／运行游戏或引擎、未视觉验收、未测工时；没有高清全覆盖率、维护净收益或任意新资产零手修结论。新证据若证明完整高规格供给在目标版本已满足，应重选而非固守Classic。

## 成套供应二改：先选扩展承诺，再选生产路线

核实：2026-10-20（UTC+8）。 **默认把首版和下一次重要扩展放在同一供应决策中。** 先列角色／环境、图标／文字、声音、动作／反馈哪些能留用，再决定是否沿原风格继续。以下是两款作品各自可追到二次修改与实际采用的制作链路，不将它们拼成一项零手修成功实验。

当前供给仍按[三档替代关系](#2-三档采用判断及替代关系)与[商业工作流](#4-商业工作流机制有价值但不能照宣传补足契约)比较现成源、参数化和原生参考编辑。2026-10-20 补核 [Scenario 原生编辑建议](https://help.scenario.com/articles/6412500128-generate-highly-consistent-outfits)及 [Telestyle V2 限制](https://help.scenario.com/articles/1130710563-telestyle-v2-style-transfer-the-essentials)，未发现需改动现行分档的新依据；下列历史链只约束扩展承诺，不判断当前生成工具的能力上限。

### 先做哪种选择

| 下一次要求 | 当前默认 | 何时改路线 |
|---|---|---|
| 新规则可由现有形体与反馈表达 | 保留合格旧资源，只补新增语义的图标、声音、说明与运行时行为 | 新旧无法辨识、规则与提示不符，或对象预算迫使不可接受的玩法削减 |
| 新角色身份、主题与动作必须保持既有独特风格 | 先确认能继续供给的合格来源，再承诺这轮内容 | 只能靠人工绘制／动画才能补齐时，本基准改范围或表示；不能把未来生成能力当已得供给 |
| 必须保玩法与风格，且接受增员 | 将原创制作、反馈与版本并存列为新生产路线 | 预算或团队条件不允许时撤回这项承诺，不把首版素材支出当扩展预算 |

 目标不是资源类别越少越好，而是重要扩展能兑现且新旧内容可读。首版完整包解决当前缺口，下一版的独特性、识别与反馈要求可能需要另一条供给路线。

### Vampire Survivors：保玩法与视觉路线，换成持续人工供给

 [2022-03-24官方路线图](https://store.steampowered.com/news/posts/?enddate=1648165210&feed=steam_community_announcements)说明原图集来自Oryx非独占Gothic资源，作者让可用精灵影响游戏设计。Steam初发为7角色、22武器、1关；成功后角色和关卡计划扩大。这里只追本作采用，资源最初为另一作品制作不构成另一段成功链。

 [2022-03-31访谈](https://www.pcgamer.com/vampire-survivors-didnt-rip-off-castlevania-sprites-after-all/)给出第二要求：部分设计被质疑过近于Castlevania，作者决定替换，同时保住原包色彩与粗轮廓风格；找到合适画师很困难，后来由画师替换部分设计。这是作者面对的适配供给成本，不是侵权裁决，也不是“原包数量耗尽迫使改玩法”。

 [10月10日官方说明](https://store.steampowered.com/news/posts/?enddate=1665412040&feed=steam_community_announcements)将资源分为保留的既有原创角色、替换的通用包角色和仍可选择的旧皮肤；旧静态图曾由Twiranux调整并制作动画，新皮肤由Glauber Kotaki制作。[10月20日正式1.0公告](https://store.steampowered.com/news/posts/?enddate=1666281806&feed=steam_community_announcements)列出新皮肤发行及Mindbender门槛调整。原稿、新稿与选择入口并存，不能把这一步描述为批量换色。

 [John O’Really的作品记录](https://johno.re/)记载2023-03至2024-01为本作带小型承包画师团队，负责生产计划、反馈与指导，也亲自做shader、像素动画和sprites。[Emergency Meeting正式产品](https://store.steampowered.com/app/2690330/Vampire_Survivors_Emergency_Meeting/)于2023-12-18发行，扩展人物、武器、地图、敌人和音乐。技术美术同时写代码与画资源，不等于全部由程序参数完成。

 **本作没有证明供给迫使删玩法或换画风；它展示了为维持扩展而改变生产方式。** 零手修项目不能把后续画师与指导的投入隐藏在“复用资产包”里。可保留已满足要求的旧件，只替换真正不符合新目标的类别。

投入与缺口： [2022-03-30访谈](https://www.pcgamer.com/vampire-survivors-creator-didnt-have-a-vision-when-he-started-making-the-game-that-allowed-him-to-quit-his-job/)自报当时插图、声音等资产支出共£1,100；这不是角色替换费用、总项目成本或后续团队预算。 未得到失败稿数量、逐件返工时间或无人工替代方案的对照，不据此估算读者费用。原包、后续定制素材和DLC联动权利分别核查，本节不推荐复制游戏资源。

### SNKRX：复用几何表现，二改仍跨图标、声音、说明和玩法预算

 本作的混合供应不是全程序化资源包。固定[6b93a64](https://github.com/a327ex/SNKRX/tree/6b93a64d694d59472375467648868ae4521d6706)中，player.lua程序绘制角色与反馈，shared.lua加载两字体，main.lua加载PNG图标及Kubbi音乐；[credits](https://github.com/a327ex/SNKRX/blob/6b93a64d694d59472375467648868ae4521d6706/arena.lua#L917-L937)另列现成声音来源。README只将代码标MIT，不能据此搬整仓资产。

 2021年6月的新增要求把直接治疗改成可拾取治疗球，并扩职业与道具。对照改前[dbdd585](https://github.com/a327ex/SNKRX/tree/dbdd585c48790271d6131623293b026639b01953)、重做[009623c](https://github.com/a327ex/SNKRX/blob/009623c0d5d9e49f68955ec42ea39fbf4b97a3dd/player.lua#L3307-L3383)及[Orb完成8acbd6b](https://github.com/a327ex/SNKRX/commit/8acbd6b1ae5955329038f345c7db6e6aaa37475e)：球沿用圆形／粒子反馈和旧治疗声，新增拾取声；同轮补职业、道具图标和普通／升级说明，修改商店池及吸附规则。音乐、字体的加载引用未变，不代表本轮校验过其二进制。

 [2021-07-09 Maintenance 1](https://github.com/a327ex/SNKRX/commit/39abf59ab3fbd54dd9e5ffce793a84f53f4b877e)又限制治疗球／金币生成，并修道具池、音量和说明错误；记录将生成限制归因性能。程序能画出球，不表示任意密度都能保原玩法。这里只核到限制实现和作者说明，未测试帧率改善。

 [发行后记录的Updates节](https://a327ex.com/posts/snkrx_log#updates)确认五次内容更新实际发布。作者自报约3–4小时／日，周更占满精力，looping约花两天，随后改为小维护加较长周期大改。这是整项开发投入，不是图形制作工时或程序化相对手绘的效率对照。[首发复盘](https://a327ex.com/posts/lessons_second_game#multiple-characters)也指出，加更多角色与被动没根治构筑效果不明显。

 **可保原风格扩机制，但先计算新增语义资源和运行时消费者。** SNKRX不是必须重做角色体系的例子；新图标如何制作、是否手修及完整权利链仍未闭合，因此也不是整套二改零手修正证。若同风格的新反馈或预算不能支持目标规则，应调整具体机制／规模，而非只继续生产更多图形。

### AI分工、验证与本项目未决项

 ✅ AI可整理新旧资源依赖，起草导入／说明映射、参数变体与回归检查。典型失败是代码与文件齐全，却漏掉新机制的图标、声音、状态说明或旧版本选择；开发者用同一扩展的实际画面、听感和规则验收整组，不让模型自评取代它。

 ⛔ 不能用上述链保证AI补齐任意同风格原创设计。VS的人工供给迁移和SNKRX的混合供给二改分别成立；二者没有共同条件、盲测或总成本对照，不排名，也不拼成“已有全流程零手修”的结论。当前可执行决定是先选扩展承诺与来源，再决定生成缺口；真实模型／引擎验证仍需另行授权。

本轮范围：公开作者记录、发行公告与固定源码阅读；未下载媒体资产、未安装、未运行游戏／引擎／模型。没有观测真实玩家效果、渲染质量或本项目制作收益。未闭合资料保留为后续验收缺口，不以来源数量充完成。

## 像素角色扩装：先核完整动作交集，再换装备

核实：2026-10-20（UTC+8）。 **固定俯视像素角色需要多人换装时，先比较已覆盖玩法的同体系图层，再为真实缺口试生成。** “完整”按身体、装备、方向、必要动作及可接受许可的交集判断；不按菜单件数或某一张预览判断。LPC 是公开成套供给候选，不是任意新增动作的保证。

### 从已有装备换到另一件，不等于增加一种动作

以下固定 Universal LPC 为 `9bf06be193b053db256b2536824af426de046aa2`。读取 definition、对应目录和组合源码，未下载或渲染图像；“有源”仅表示所需路径存在，不代表轮廓、握点或循环已经验收。

| 同一角色的变化 | 固定源覆盖 | 选择与缺口 |
|---|---|---|
| 初版 adult male＋chainmail＋flail，走路／挥砍 | 身体与锁子甲有walk／slash；连枷有walk及`slash_oversize`前后层 | 🧪 可从现成层组合起步，保源、配置与署名；仍验四向遮挡／握点 |
| 换 flail 为 waraxe，保走路／挥砍 | 战斧同样有walk／hurt／`slash_oversize`；可保身体、衣服与动作框架 | 先换装备选择，不重生整个人；最终图集及消费者仍要重验 |
| 第二改增加持武器 run | 身体与锁子甲有run，两武器既不声明run，也没有该目录 | 先换已有完整覆盖的装备或取消非核心跑步；不能当仅改配置 |

源分别见[身体][lpc-body]、[锁子甲][lpc-mail]、[连枷][lpc-flail]、[战斧][lpc-axe]及同SHA的`spritesheets`目录。两武器的根目录包含`walk`、`hurt`、`behind`、`attack_slash`；不能把身体能跑当装备也能跑。halberd另有`thrust_oversize`，并不因此补齐run。

**筛选只帮助找候选，不替整组验收。** [动作筛选][lpc-filter]按“至少命中一个启用动作”通过，勾walk＋run仍会保留仅支持walk的武器；只筛run才排除它们，无元数据也默认兼容。许可筛选同样不是逐实际图层的完整权利审查。

[渲染路径][lpc-render]将custom层与标准层分开处理，标准动作没有声明就跳过；custom区域提取已有base动作，不生成新动作。静态路径据此预期上述run区域不绘制这两件武器，并非本轮已观测的画面。`slash_oversize`的[布局声明][lpc-custom]为192像素、四方向各六帧，不能让64格消费者直接套用；图集切分、pivot与攻击事件仍需项目适配。

元数据还可能与文件不同：[腿甲修订][lpc-leg-change]给definition加了run，但新增图在feet路径；该固定版`spritesheets/legs/armour/plate/male`目录11个PNG没有run，尽管definition及CREDITS都有记录。缺源与错层序应分开诊断，不用补元数据假装补画完成。

### 真实采用链支持复用，不支持无美术投入

Herodom 的[官方资料][herodom-kit]连接角色生成器，并明确与美术合作、委托后回馈社区。[2018生成器原帖][herodom-tool]说明作者为自己游戏补入旧工具未收录的资源；同帖鞋子遮住长袍的层序问题，经配置修复后有报告者确认。这类组合错误可修结构，但不代表缺帧也能靠排序补齐。

[2019武器原作][herodom-weapons]明确为该游戏委托，作者列三种武器的walk／slash／hurt，只有halberd有thrust；Herodom随后确认纳入生成器。当前固定目录与这个有限范围一致。[游戏开发原帖][herodom-dev]在2020年已发行后计划玩家自定义并追加委托；[发行历史][herodom-store]5.1（2021-03-11）加入wardrobe身体／发型。公开成套供给可复用，但扩大交集曾需要真正的新美术，费用与工时未知。

### 本样本的商业许可路线与保留成本

**👀 本链可按共同的CC BY-SA路线评估，不按“生成器免费”统一放行。** 指定male身体、锁子甲、两武器的credits均给CC BY-SA 3.0选项；保存实际体型与图层的作者、作品、来源、许可、原有修改说明，并在游戏中可发现地展示或链接。锁子甲notes还记bluecarrot16，不能只抽authors数组。

按[CC BY-SA 3.0 §4](https://creativecommons.org/licenses/by-sa/3.0/legalcode.en)，组合／改色等改作可采用同元素后续版本，例如CC BY-SA 4.0；保原件许可，改作标明变化，不给相关资产加限制或限制许可权利的技术措施。不能满足发行安排时，换逐件核清的OGA-BY／CC0组合或另取授权。[工具GPL §2](https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/LICENSE)与素材许可分开，单纯使用工具不自动把独立游戏代码改成GPL；复制／分发工具代码另核。

武器原作现在还列OGA-BY，而固定生成器的两武器改作仅列SA／GPL，本轮未把原作新增许可外推全部后续贡献。身体不同体型／动物部件也不能共享一份笼统放行。上述共同SA路线避免为本题扩成全库清权；不保证所有LPC资源适用。

[配置导出][lpc-json]保存选择、显示／动画／许可筛选及layers、credits，但导入只恢复状态；没有上游SHA或图片字节。应把具体源版本与配置一起留存，否则仅有JSON不能保证日后重建相同角色。

### 生成对照：换装已有帧与补新动作分开

**先选覆盖交集，再限定生成缺口。** [PixelLab换装](https://www.pixellab.ai/docs/tools/transfer-outfit-pro)对已有帧改衣服；32–64像素最多15帧，65–80最多8帧，81–256最多3帧。192格攻击需拆批，跨批风格／接触连续性未知；这个入口不负责补原本不存在的run。既有WP2的许可与API／扩展入口区别继续适用。

新动作可另比较[文本动画](https://www.pixellab.ai/docs/tools/animate-with-text-new)或[骨架逐帧接口](https://www.pixellab.ai/pixellab-api)，但首帧保留、姿态输入不承诺LPC图层可重组或所有方向／动作一致。先清输入、服务和改作权利，不把商业输出声明当清除SA义务；未核清这份SA源的服务使用条件，就改用权利完整的输入，不默认上传。有限生成仍需人工绘补才合格，退回完整现成源或缩动作，不继续无限补帧。

AI可核目录、全动作交集、批量配置和署名缺口；易把ANY当ALL、把credits行当素材、忽略大帧布局。人验真实大小的辨识、四向遮挡、握点、攻击事件、循环与换装后身份。本轮只读公开制作链、许可和固定源码／目录；没有运行组合器、游戏、模型或引擎，未证明零手修通过率、产量或成本收益。

[lpc-body]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sheet_definitions/body/body.json
[lpc-mail]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sheet_definitions/torso/torso_chainmail.json
[lpc-flail]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sheet_definitions/weapons/blunt/weapon_blunt_flail.json
[lpc-axe]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sheet_definitions/weapons/blunt/weapon_blunt_waraxe.json
[lpc-filter]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sources/state/filters.ts#L172-L188
[lpc-render]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sources/canvas/renderer.ts#L389-L480
[lpc-custom]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sources/custom-animations.ts#L298-L335
[lpc-leg-change]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/commit/2301397aa4b56bb48bb5ff5074d65a4d42af7b6a
[lpc-json]: https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/9bf06be193b053db256b2536824af426de046aa2/sources/state/json.ts#L143-L157
[herodom-kit]: https://sanderfrenken.github.io/herodom-presskit/
[herodom-tool]: https://opengameart.org/forumtopic/lpc-updated-spritesheet-generator
[herodom-weapons]: https://opengameart.org/node/108102
[herodom-dev]: https://opengameart.org/forumtopic/herodom
[herodom-store]: https://apps.apple.com/us/app/herodom/id1371997444
