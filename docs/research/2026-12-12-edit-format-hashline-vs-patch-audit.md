# 2026-12-12 核查：编码 Agent 编辑接口（Hashline 锚点 vs `str_replace` vs `apply_patch`）可靠性与静默错改

> **结论先行**：编码 Agent 的失败往往不在「模型写不出正确逻辑」，而在**编辑接口逼迫模型逐字复现旧代码或依赖会漂移的行号**。2026 年一手实证表明，给每行分配短锚点并拒绝模糊匹配的 **Hashline / 锚点编辑** 可显著降低非原生微调模型的补丁失败率并消除陈旧上下文下的静默错改；但它**并非全场景默认最优**——对原生 RL 训练过 `apply_patch` 的 GPT 系列模型，或极小文件整文件重写，强换陌生编辑格式反而可能引入回归与读侧锚点 token 税。工程上应按「模型原生训练耦合度 + 文件体量 + 是否允许静默错改」选型，而非迷信单一格式。

---

## 一、一手证据核查（2026-02 至 2026-11）

### 1. 为什么模型容易在编辑环节翻车（核心机理）

语言模型没有「原样复制片段」的底层操作，只能逐 token 重新生成旧文本。Wasowski（2026-09-24）指出，凡是要求模型复现大段原文（`str_replace` / `unified_diff`）的接口，都会把缩进、引号、空白与分词边界风险转化为编辑失败或懒惰省略（`# ... rest unchanged`）；Aider 基准中仅更换编辑格式就把同一模型（GPT-4 Turbo）在 89 个 Python 重构任务上的成功率从 **26% 提到 59%**。

### 2. Can Boluk《The Harness Problem》与 Hashline 锚点演进

- **初代 Hashline（`oh-my-pi`，2026-02-12）**：读文件时在每行前加 `line_number:hash|`（如 `2:f1| return "world";`，哈希忽略首尾空白避免格式化击穿锚点），编辑时仅引用行号+短哈希而不复现旧代码。在 16 款模型（约 \$300 评测预算）上，Hashline 在 **14/16 模型**上打平或超越 `apply_patch`（相对 `apply_patch` 平均提升约 +15 分，相对 `str_replace` 平均 +8%）；Grok Code Fast 1 从 **6.7% 跃升至 68.3%**，且因消除失败重试循环使输出 token 下降 **61%**；反观 `apply_patch` 在 Grok 4 上补丁失败率达 **50.7%**（在 GLM-4.7 等非 OpenAI 模型上同样超过 50%），暴露出该格式与 OpenAI 后训练分布强耦合。
- **分配式 5 字符锚点（`pi-hashline-edit-pro` v7.2.1，2026-11-29）**：把初代「内容派生哈希」升级为**会话级独占分配的 5 字符小写锚点**（`anchor│content`）：
  1. **防同名行冲突**：字节完全相同的两行（如重复 `return null;` 或 `}`）绝不共享锚点，彻底杜绝模糊匹配改错位置；
  2. **跨编辑锚点稳定**：未修改行保留原锚点，下游不再因上方增删行而发生行号漂移；
  3. **写前校验与零静默错改**：文件在磁盘变更或锚点过期时写前直接拒改（`[E_STALE_ANCHOR]` / `[E_RANGE_STALE]`），并在错误中附带最新锚点免去一次额外 `read`；
  4. **分词器友好表**：从 9 款主流开源权重分词器（DeepSeek V4/V4.1、Qwen 3.5、Gemma 4、GLM 5.3 Flash、Hy4-preview、MiniMax M3、MiMo V2.5、Kimi K3）交集筛选 1,353,139 条 5 字符锚点，确保单个 `anchor│` 最多占 3 个 token；
  5. **防误改与并发批处理**：`replace_match` 强制标识符边界隔离（`[E_MATCH_NOT_ISOLATED]` 防止把 `Context` 误替进 `createContext`）；同消息多处编辑按 pre-batch 状态校验区间不重叠（`[E_BATCH_OVERLAP]`）后原子落盘。

### 3. 反例与适用边界：何时**不要**强上 Hashline

- **原生后训练耦合（OpenCode 源码反例）**：Wasowski（2026-09-24）指出 OpenCode 工具注册表显式判断仅对 `gpt-*`（排除 `oss` 与 `gpt-4`）启用 `apply_patch`；`pi-hashline-edit-pro` 本身也内置 `disableOnModels` 逃生舱，允许对已深度绑定 `apply_patch` 的模型关闭锚点工具以免指令打架。
- **读侧 Token 税与生态侵入**：每行附加 `anchor│` 前缀会带来固定的读侧 token 开销（短行密集文件约 15%–25%）；且覆盖内置 `read` 会破坏依赖行号输出的既有 Prompt、Skill 或 Hook；持久化 SQLite undo 表含完整改前/改后原文，需按敏感数据做 `0600` 权限隔离。
- **小文件与大面积重写**：文件很短（例如 < 60 行）或重写比例超过半数时，整文件原子写入比逐块/逐行锚点更省输出且少出错。

**依据**：`pi-hashline-edit-pro` v7.2.1 官方文档（2026-11-29, https://pi.dev/packages/pi-hashline-edit-pro）、Wasowski *Harness Engineering — apply_patch vs str_replace vs unified diff*（2026-09-24, https://levelup.gitconnected.com/harness-engineering-apply-patch-vs-str-replace-vs-unified-diff-the-edit-format-as-a-harness-92ce33b45c1d）、Can Boluk *The Harness Problem* 二手交叉引证（Agent Native https://www.agentnative.dev/harness-engineering 、Hive #4752 https://github.com/aden-hive/hive/issues/4752 、DEV Community https://dev.to/alexchen31337/the-harness-problem-is-real-and-the-edit-tool-is-where-it-starts-nff ）；核实 2026-12-12。

---

## 二、四种编辑接口工程选型表

| 编辑接口 | 核心机制 | 典型失效模式 | 适用场景 | 避坑红线 |
| :--- | :--- | :--- | :--- | :--- |
| **`apply_patch` / `unified_diff`** | 上下文行 + 增删 hunk 补丁 | 非原生训练模型失败率 >50%；空白/缩进轻微漂移即 hunk 拒收 | 原生 RL 训练过 `apply_patch` 的 OpenAI GPT 系列模型 | 切勿把 `apply_patch` 直接泛化给非 OpenAI 或中小开源模型 |
| **`str_replace`（精确搜索替换）** | 复现旧子串 → 替换为新子串 | 空白/缩进错一字符即失败；若允许「只替首个命中」遇重复样板会**静默错改** | 模型熟悉、代码块唯一且局部改动小的通用 CLI | 严禁默认模糊匹配或静默只改首个命中；多处命中必须报错要求扩大上下文 |
| **`line_number_patch`（裸行号补丁）** | 按起止行号覆盖替换 | 上游增删行或多 hunk 顺序写会导致行号漂移并**静默错改错误语句** | 仅限单次只读后立即单 hunk 写入且加了文件 mtime/hash 锁的内部脚本 | 严禁作为并发或多轮 Agent 主编辑接口 |
| **`hashline_anchor`（分配式内容锚点）** | 每行独占短锚点 + 写前校验 + 区间原子批处理 | 读侧增加约 15%–25% 锚点 token 税；覆盖原生 `read` 影响旧 Hook/Skill | 跨模型 harness、高重复样板文件、多 hunk 批量编辑、严禁静默错改的生产仓 | 为原生 `apply_patch` 模型留 `disableOnModels`；<60 行整改直接用全文件写 |

---

## 三、本地离线可复验实验（`experiments/edit-format-reliability-bench/`）

为离线复现上述失效边界，本仓实现纯 Python 3 标准库基准 `experiments/edit-format-reliability-bench/bench_edit_formats.py`（12 项确定性正反/边界自测），在 5 类场景下对比 `unified_diff`、`str_replace`（首命中 vs 严格唯一）、`line_number_patch` 与 `hashline_anchor`：
1. **并发上游行号偏移（陈旧上下文）**：`line_number_patch` 在旧行号静默覆写错误语句（**静默错改**）；`hashline_anchor` 写前拒改返回 `E_STALE_ANCHOR` 并附带最新锚点。
2. **重复样板代码（双份完全相同语句块）**：首命中 `str_replace` 静默改错第一个处理器；严格 `str_replace` 拒收（`E_AMBIGUOUS_MATCH`）；分配式 `hashline_anchor` 精准命中第二个副本，零静默错改。
3. **空白/缩进漂移**：`str_replace` 与 `unified_diff` 因旧文本缩进差两格失败；`hashline_anchor` 凭锚点定位并忽略行尾空白，一次成功。
4. **同轮多 Hunk 编辑**：自顶向下 `line_number_patch` 因首段增行导致第二段错位静默错改；`hashline_anchor` 批处理校验不重叠区间后原子应用，并在区间重叠时返回 `E_BATCH_OVERLAP` 整批拒写。
5. **读侧 Token 税反例**：量化测量短文件上 `anchor│` 带来的读侧 token 增量，验证何时整文件重写更经济。

---

## 四、未验证结论（显式边界）

- **未验证**：**在线多模型（GPT-5.x / Claude Opus 5 / DeepSeek V4.1 / Qwen4 等）在真实多仓库任务上切换四种编辑接口的真实首次编辑成功率、重试轮数与总账单成本对比**。本轮仅完成一手基准/实现文档核查与本地离线确定性故障模型复现，尚未跑在线多模型配对实验。
