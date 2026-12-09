# 21 · 从成熟开源 Agent 借什么，不借什么

> 比较依据见[同题比较](research/2026-10-12-long-task-evidence.md#p57复用循环与跨次控制的同题比较)与[既有核查范围](research/2026-10-12-community-source-records.md#21-页历史页头)。

## 30 秒结论

**✅ 先借跨次接收机制与确定性门禁，不先搬整套重型框架。** 对重复代码／CI／依赖维护，让单主循环 Agent 核当前状态、改代码和收集检查；用薄确定性代码守住主干滑动冲突预检、树哈希收据、压缩溯源与人工接管边界；人决定业务取舍和风险。

**第一步：用同一个维护请求核对现成 SDK 与原生委派能否覆盖，只为覆盖不了的跨次责任补自有控制层。** 核对三项：现成 SDK 能否完整交付；原生委派能否覆盖批量目标；哪些跨次责任才需要自有控制层。详见 [16](16-building-agents.md#同一个维护请求三种实现怎么接收)；候选与评级见第 1 节表格。

**⛔ 不靠提示词承诺“全检查了”，不搞 PM／Architect／QA 空谈传话，也不让旧绿灯跟着新提交走。** 原生能力已覆盖就删重复层；新增层若漏项、阻塞无关任务或把维护负担转回人，停对应自动动作并收窄覆盖。

## 当前最高水平

**优先复用“跨次版本接收”“单主循环＋只读探索隔离＋确定性验证器”与“持久执行环境”三项机制，而非照搬多角色编排框架。** 2026 下半年的五组一线工程与开源参照指向同一收敛方向：
- **Shopify River 维护复盘**（Erin Son、Kaiyi Li，2026-09-02）：比较的是仓库主干继续滑动后的补丁重放、相邻 lockfile 保留与接收，而非一次性生成补丁；
- **Cursor Cloud Agent 复盘**（Josh Ma，2026-06-02）：撤去早期硬编码的任务步骤编排，把自主规划还给模型，系统只守持久容器环境与验收边界；
- **`mini-swe-agent`（`v2.4.6`）与 OpenCode（`v2.4`）**：前者用约 100 行核心 Python 单循环配纯 shell 工具在 SWE-bench Verified 拿到 `>74%`，证明循环本身无需复杂图状态机；后者用默认全权限 `build` 主代理配只读 `plan`／`@general` 搜索子代理，隔离高噪探索而不拆碎写权限；
- **OpenHands（`v1.51.0` / Software Agent SDK）**：将动作提议、确认策略、容器执行与 EventStream 压缩解耦为独立类型契约，支撑批量 CVE 修复流水线。

**可行基线是现成 Agent＋仓库 CI；以下开源与生产实现用于按缺口借用跨次控制机制。**

**依据**： [River 维护复盘](https://shopify.engineering/river-vulnerability-remediation)、[Cursor 云端 Agent 复盘](https://cursor.com/blog/cloud-agent-lessons)、[mini-swe-agent 仓库](https://github.com/SWE-agent/mini-swe-agent)、[OpenCode 仓库](https://github.com/anomalyco/opencode)与 [v2.4.0 更新日志](https://opencode.ai/changelog/v2.4.0)、[OpenHands Software Agent SDK](https://github.com/OpenHands/software-agent-sdk)；核实 2026-12-08。

## 1. 选择依据

**按缺口借机制，不按功能多少选整包。** 上节核对项覆盖不了的部分，才从下表选择对应机制；下表是源码候选，不是安装清单。

| 项目 / 观察版本 | 值得借鉴 | 不应直接照搬 | 评级 |
|---|---|---|---|
| **mini-swe-agent**（`v2.4.6`） | 约 100 行同步单主循环、无有状态工具包装、纯进程输出截断与独立容器部署（Docker／Podman／Bubblewrap） | 把纯 Bash 无结构化权限拦截直接搬进含生产凭证的宿主机 | ✅ 自建最小循环与评测基线首选参照 |
| **OpenHands**（`v1.51.0` / SDK） | 把动作提议、授权、容器执行、观察结果分开；事件流压缩与会话转项目；联动 Trivy／Grype 自动提 CVE 修复 PR | 风险分类器等于已开启审批（默认含 `NeverConfirm`）；事件回放等于外部动作 exactly-once | 🧪 容器化流水线与自建执行器强参照 |
| **OpenCode**（`v2.4` / `@opencode/cli`） | `build`（主写循环）与 `plan`（默认禁写只读探索）一键切换、`@general` 搜索子代理隔离上下文、Git 会话级 diff 审阅树 | 未鉴权暴露本地 HTTP／mDNS 服务（早期 `opencode-ai < 1.0.216` 曾爆出 [`CVE-2026-22812`](https://github.com/advisories/GHSA-vxw4-wv6m-9hhh) 驱动式 RCE）；盲信限时免费模型的数据留存条款 | ✅ 借鉴主写＋只读子代理分层；自托管须锁本地端口鉴权 |
| **Aider**（2026-05-22 commit） | 小而可审阅的 Git 变更、检查点、严格区分用户既有脏文件与 Agent 修改 | 自动提交用户原有改动；把 `git undo` 当作数据库／外部 API 副作用回滚 | ✅ 借鉴其原子 Git 提交与脏工作区隔离 |
| **Superpowers**（`v7.0.1` / 10-21） | 有范围的实现／评审交接、RED／GREEN 证据、批处理同形改动、小任务直做分流 | 每个小改都冷启动多个 reviewer；计划、测试与评审共享同一错误假设（`#2470`） | 🧪 机制级按需分流试用 |
| **Spec Kit**（2026-10-10 commit） | 稳定需求／场景 ID、实现后 converge、不改需求来适配错误结果；独立 bug 流程 | 让自然语言总结自己决定验收分母；对机械任务套全部 SDD | 🧪 中大型需求 |
| **OpenSpec**（`1.14.3` / 10-06 commit） | 增量 change 包、按实际 artifact 身份核对、严格区分 `not-applicable` / `not-verified` / `passed` | 文本模板测试通过就宣称真实模型遵循；为小改新增多份重复真相源 | 🧪 存量系统跨角色变更 |
| **GSD Core**（2026-10-10 commit） | 机器可读 handoff 与简短人工摘要、pending job、未提交改动、只读诊断再恢复 | 全套状态机直接移植、写死窗口／压缩阈值、旧状态阻塞无关阶段（`#5291`） | 🧪 长程恢复与压缩账本思想 |

**评级是本仓库的设计判断，不按关注度或 star 排名选型。**

**依据**： 已读取的源码／文档（[mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)、[OpenHands SDK](https://github.com/OpenHands/software-agent-sdk/tree/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9)、[OpenCode](https://github.com/anomalyco/opencode)与 [GHSA-vxw4-wv6m-9hhh](https://github.com/advisories/GHSA-vxw4-wv6m-9hhh)、[Aider](https://github.com/Aider-AI/aider/commit/5dc9490bb35f9729ef2c95d00a19ccd30c26339c)、[Superpowers](https://github.com/obra/superpowers/tree/bb92a77741419a4ab5f06e711a283343f1ada0c3)、[Spec Kit](https://github.com/github/spec-kit/tree/0443760542e7e5269724744a2ac55c4bd386d095)、[OpenSpec](https://github.com/Fission-AI/OpenSpec/tree/9111a7654d7800391459431fff4eaf66e33a3d2e)、[GSD Core](https://github.com/open-gsd/gsd-core/tree/651bd2f5ee100bb32118ab7e429bdfb1649b0f41)）；核实 2026-12-08。

## 2. 有用的机制与反例

**从上述开源源码与一线生产复盘提炼，真正决定长程交付质量的不是提示词修辞，而是以下 6 条跨次控制机制与 4 条高频反模式。**

### 下一次提交：先核目标，再接收结果

**机制 ①（主干滑动后的补丁重放与冲突预检）：接收结果前先核需求仍有效、谁在接管、检查绑定当前主干合并后的最新 Tree SHA。** 异步后台 Agent（如夜间 CVE 修复、依赖升级或长程 PR 修改）跑完时，`origin/main` 往往已经向前推进了数十个提交。

Shopify 的 River 报告在过期依赖 PR 上保住相邻 lockfile 升级、丢弃旧 SHA 的 CI 绿灯；有人接管的分支不动，新业务证据也曾使它撤回自己的补丁。但一次提示要求遍历全部任务，实际只复查最老一项。Agent 整理证据与最小待决问题，人决定业务语义和风险。漏项时由已有系统或薄代码补枚举、去重与版本保证；原文说这些“should become deterministic”，不是全部已实现。

```mermaid
flowchart TD
  Wake["新提交或定时唤醒长程任务"] --> CheckGoal["1. 需求仍有效且分支未被人工接管？"]
  CheckGoal -->|"人工已接管或需求已取消"| Stop["停止覆盖，仅输出交接摘要"]
  CheckGoal -->|"仍由 Agent 负责"| Replay["2. git merge-tree --write-tree 内存预检最新主干合并"]
  Replay -->|"退出码非 0 (存在冲突)"| Conflict["提取冲突文件清单，交隔离工作树消解或转人工裁决"]
  Replay -->|"退出码 0 (产出新合成 tree_sha)"| BindSHA["3. 作废旧 SHA 绿灯，在合成 tree_sha 隔离环境重跑必跑门禁"]
  BindSHA --> Tally["4. 逐项核对 passed / failed / not_run (严禁把未运行项折算为通过)"]
  Tally -->|"全部必跑项基于当前树 passed"| Ready["交回绑定最新 tree_sha 的可审补丁与回执"]
  Tally -->|"存在 failed 或 not_run"| Hold["保留阻塞项与原始错误交人裁决"]
```

**工程落地：用 Git 2.38+ 的 `git merge-tree --write-tree` 在对象库内做零污染预检。** 不必先 `git checkout` 或弄脏当前工作树，就能在毫秒级算出候选分支与最新主干合并后的精确 `tree_sha` 与冲突文件列表：

```python
#!/usr/bin/env python3
"""Zero-worktree sliding-branch conflict precheck via git merge-tree --write-tree."""
from __future__ import annotations
import subprocess
from pathlib import Path


def precheck_sliding_replay(repo: Path, target_ref: str, agent_ref: str) -> dict[str, object]:
  base = subprocess.run(
    ["git", "-C", str(repo), "merge-base", target_ref, agent_ref],
    text=True, capture_output=True, check=True,
  ).stdout.strip()
  target_sha = subprocess.run(
    ["git", "-C", str(repo), "rev-parse", f"{target_ref}^{{commit}}"],
    text=True, capture_output=True, check=True,
  ).stdout.strip()
  # In-memory 3-way merge without touching index or working tree
  proc = subprocess.run(
    ["git", "-C", str(repo), "merge-tree", "--write-tree", "--name-only", target_ref, agent_ref],
    text=True, capture_output=True,
  )
  lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
  merged_tree = lines[0] if lines else ""
  if proc.returncode == 0:
    return {
      "clean": True,
      "merge_base": base,
      "target_head_sha": target_sha,
      "merged_tree_sha": merged_tree,
      "conflicted_files": [],
      "requires_reverify": base != target_sha,  # Target slid forward -> old CI green is stale!
    }
  return {
    "clean": False,
    "merge_base": base,
    "target_head_sha": target_sha,
    "merged_tree_sha": None,
    "conflicted_files": lines[1:],
    "requires_reverify": True,
  }
```

**怎么验证这条：** 让同一 CI／依赖请求在下一次主干变化后继续，所有路线都须保住主干无关新改动、作废旧绿灯并说明真正关闭了什么。缺失结果就留未完成，不能靠降低接收标准维持自动化。

**依据**： [River 维护复盘](https://shopify.engineering/river-vulnerability-remediation)、[Git `merge-tree` 官方手册](https://git-scm.com/docs/git-merge-tree)；本仓沙盒双分支滑动与冲突合成仓实测通过；核实 2026-12-08。

### 接收外部回执：保留未运行项

**机制 ②（绑定 Git Tree SHA 的结构化验证收据）：把必需检查逐项对上，绑定精确 `tree_sha`，未运行项与零用例项严禁折算为通过。** Anthropic 安全参考实现的 [`harness/artifacts.py`](https://github.com/anthropics/defending-code-reference-harness/blob/d3bea6b5793b5f3d59a75ebe69a58efa88383145/harness/artifacts.py) 允许无测试命令或未再攻击时总 `passed` 仍为真；Agent 必须保留 `not_run` 分项交人裁决，何时只补领域验收见 [16](16-building-agents.md#专用维护先现成入口再补领域证明链)。

下面给出可直接落地的**结构化验证收据 JSON Schema（Draft 2020-12）**与**确定性校验函数**：

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "TreeBoundVerificationReceipt",
  "type": "object",
  "additionalProperties": false,
  "required": ["task_id", "head_sha", "tree_sha", "env_fingerprint", "human_takeover", "checks"],
  "properties": {
    "task_id": { "type": "string", "minLength": 1 },
    "head_sha": { "type": "string", "pattern": "^[0-9a-f]{40}$" },
    "tree_sha": { "type": "string", "pattern": "^[0-9a-f]{40}$" },
    "env_fingerprint": { "type": "string", "minLength": 8 },
    "human_takeover": { "type": "boolean" },
    "checks": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["id", "cmd", "status", "exit_code", "tests_ran", "tests_skipped"],
        "properties": {
          "id": { "type": "string", "minLength": 1 },
          "cmd": { "type": "string", "minLength": 1 },
          "status": { "type": "string", "enum": ["passed", "failed", "not_run"] },
          "exit_code": { "type": ["integer", "null"] },
          "tests_ran": { "type": "integer", "minimum": 0 },
          "tests_skipped": { "type": "integer", "minimum": 0 },
          "reason": { "type": "string" }
        }
      }
    }
  }
}
```

配套的零依赖 Python 收据校验器（拒绝树哈希漂移、拒绝人工接管覆盖、拒绝 `not_run`／`tests_ran == 0`／带 skip 假绿）：

```python
#!/usr/bin/env python3
"""Deterministic validator for Git-tree-bound verification receipts."""
from __future__ import annotations
import os, re, subprocess, tempfile
from pathlib import Path
from typing import Any

HEX40 = re.compile(r"^[0-9a-f]{40}$")


def current_worktree_sha(repo: Path) -> str:
  """Hash tracked + untracked non-ignored files using a temporary Git index (gstack-wtree style)."""
  with tempfile.NamedTemporaryFile(prefix="receipt_idx_", delete=False) as tmp:
    idx_path = tmp.name
  try:
    env = {**os.environ, "GIT_INDEX_FILE": idx_path}
    subprocess.run(["git", "-C", str(repo), "read-tree", "HEAD"], env=env, check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], env=env, check=True, capture_output=True)
    return subprocess.run(
      ["git", "-C", str(repo), "write-tree"], env=env, text=True, check=True, capture_output=True,
    ).stdout.strip()
  finally:
    Path(idx_path).unlink(missing_ok=True)


def validate_receipt(receipt: dict[str, Any], expected_tree_sha: str,
                     required_gates: set[str], expected_env_fp: str) -> tuple[bool, list[str]]:
  reasons: list[str] = []
  if receipt.get("human_takeover") is True:
    reasons.append("human_takeover_active: stop automated overwrite")
  for field in ("head_sha", "tree_sha"):
    if not HEX40.fullmatch(str(receipt.get(field, ""))):
      reasons.append(f"invalid_{field}")
  if receipt.get("tree_sha") != expected_tree_sha:
    reasons.append(f"stale_tree_sha: receipt={receipt.get('tree_sha')} != current={expected_tree_sha}")
  if receipt.get("env_fingerprint") != expected_env_fp:
    reasons.append("env_fingerprint_mismatch")
  by_id = {item["id"]: item for item in receipt.get("checks", []) if "id" in item}
  for gate in sorted(required_gates):
    chk = by_id.get(gate)
    if not chk:
      reasons.append(f"missing_required_gate:{gate}")
    elif chk.get("status") != "passed" or chk.get("exit_code") != 0:
      reasons.append(f"gate_not_passed:{gate}({chk.get('status')})")
    elif chk.get("tests_ran", 0) <= 0 or chk.get("tests_skipped", 0) > 0:
      reasons.append(f"gate_zero_or_skipped_tests:{gate}(ran={chk.get('tests_ran')},skip={chk.get('tests_skipped')})")
  return (len(reasons) == 0, reasons)
```

**依据**： [Anthropic 安全参考实现的结果类型](https://github.com/anthropics/defending-code-reference-harness/blob/d3bea6b5793b5f3d59a75ebe69a58efa88383145/harness/artifacts.py)；本节下方 gstack 指纹机制对照；核实 2026-12-08。

### 评审越多不一定越好

**机制 ③（单主循环 + 只读探索子代理 + 确定性验证器）：默认保持单一写主循环，拒绝 PM／Architect／Coder／QA 多角色自然语言传话。** 机械修改直接执行和测试；普通功能按风险加一次独立代码审查；安全、数据和并发风险再加专门门禁。

为什么早期流行的“模拟软件公司多角色扮演（PM → 架构师 → 程序员 → QA 逐层对话）”在 2026 下半年被一线工程淘汰？三方实证给出了清晰机制原因：
1. **有损自然语言传话筒（Telephone Game）与共享盲点**：每次跨角色转述都会丢失源码行号、类型签名和隐式不变量；更致命的是当 QA 与 Coder 共享同一份错误上游计划时（如 Superpowers [`#2470`](https://github.com/obra/superpowers/issues/2470) 暴露的计划—测试—评审三方共盲），多角色互评只会相互背书制造假绿。
2. **缓存击穿与成倍冷启动税**：每个新角色的系统提示词不同，无法复用主循环的 Prompt Cache 前缀；本仓 [19 §5](19-experiments.md#5-e2子-agent-的成本) 与 [13 社区 35 次实测](13-frontier-radar.md#本周-top-5)均观察到拆分多角色/多代理带来 1.6x–2.0x 成本与 2x+ 墙钟延迟，而 Superpowers [`#1120`](https://github.com/obra/superpowers/issues/1120) 也推动其新版收缩评审范围并支持批处理。
3. **单主循环配只读探索子代理已足够解决上下文污染**：[`mini-swe-agent`](https://github.com/SWE-agent/mini-swe-agent) 证明单主循环配真实终端反馈即可解决超 `74%` 的 SWE-bench Verified 任务；OpenCode `v2.4`（`build` 主写循环 + 默认禁写的 `plan`/`@general` 搜索子代理）与 Claude Code 内置 Explore 子代理则只在**跨几十个文件做高噪大海捞针**时派出只读子代理，只读子代理返回精确文件路径与符号定位，写代码与修报错始终留在同一主循环，最后交给零幻觉的确定性测试/编译器裁决。

```mermaid
flowchart LR
  subgraph AntiPattern["⛔ 反模式：重型多角色扮演传话"]
    PM["PM Agent (自然语言规格)"] --> Arch["Architect Agent (脱离源码画图)"]
    Arch --> Dev["Coder Agent (猜接口写补丁)"]
    Dev --> QA["QA Agent (共享上游盲点写假绿测试)"]
  end
  subgraph BestPractice["✅ 2026 生产范式：单主循环 + 只读探索 + 确定性门禁"]
    Main["单主写循环 (保持完整文件编辑上下文与缓存前缀)"] -->|"高噪跨目录检索"| RO["只读探索子代理 (禁写，仅回传精确路径:行号)"]
    RO --> Main
    Main -->|"提议完成"| Gate["确定性验证器 (单测 / 类型 / 构建 / Playwright 退出码)"]
    Gate -->|"非 0 + 原始报错"| Main
  end
```

**依据**： [Superpowers #1120](https://github.com/obra/superpowers/issues/1120)、[Superpowers #2470](https://github.com/obra/superpowers/issues/2470)、[Cursor Cloud Agent 复盘](https://cursor.com/blog/cloud-agent-lessons)、[mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)、[OpenCode Agents 架构](https://github.com/anomalyco/opencode)；核实 2026-12-08。

### 改名不能让验证器悄悄漏项

**机制 ⑤（稳定规格 ID 与脏工作区原子检查点）：从 spec 取稳定 ID 和输出路径，而不是按默认文件名猜测；写文件前快照用户既有脏改动。** OpenSpec [`#2027`](https://github.com/Fission-AI/OpenSpec/issues/2027) 的用户报告涉及自定义 artifact 名称与硬编码验证假设冲突；对应测试已区分未验证状态。模板测试只证明生成的指令含要求，不证明模型一定执行。借用 Aider 的检查点思路时，开工前先记录 `git status --porcelain` 的既有脏路径集合，Agent 提交或回滚只触碰本轮新增/受委托文件，绝不把本地 `git checkout --` 当成外部数据库或第三方 API 的副作用回滚。

**依据**： [OpenSpec #2027](https://github.com/Fission-AI/OpenSpec/issues/2027)、[OpenSpec 修复测试](https://github.com/Fission-AI/OpenSpec/blob/9111a7654d7800391459431fff4eaf66e33a3d2e/test/core/templates/verify-change.test.ts)、[Aider Git 检查点实现](https://github.com/Aider-AI/aider/commit/5dc9490bb35f9729ef2c95d00a19ccd30c26339c)；核实 2026-10-21。

### 恢复机制也可能成为复杂度来源

**机制 ④（状态压缩 Compaction 时的事实溯源保留契约）：恢复与压缩记录要版本化、任务隔离，必须用代码直提账本锁死“精确报错、改动路径、未跑门禁与未知副作用”，严禁只靠一段散文总结续跑。** 原 `gsd-build/get-shit-done` 已归档并指向 GSD Core；GSD [`#5291`](https://github.com/open-gsd/gsd-core/issues/5291) 报告旧验证状态阻塞无关阶段，`#4909` 讨论提示、CLI 与产物漂移。自由文本摘要压缩经常把 `TypeError at src/auth/token.ts:142` 概括成“鉴权测试有小问题”，导致压缩后 Agent 重新盲搜全仓或漏跑浏览器门禁。

无论使用宿主内置 `/compact`、OpenHands EventStream 压缩还是自定义滑动窗口，压缩块都必须由确定性代码从轨迹直提以下四类不可丢失锚点，与短意图摘要并排注入新窗口首部：

| 必留溯源字段 | 必须由代码直提的精确内容（禁止模型自由改写） | 防止哪类压缩后失忆事故 |
|---|---|---|
| `base_and_worktree` | 起始 `head_sha`、当前工作树 `tree_sha`、用户既有脏文件排除列表 | 压缩后误回滚用户原有未提交修改，或在错误分支继续写 |
| `touched_files_diff` | 本任务已修改/新增文件的精确相对路径与 `git diff --stat` 行数 | 忘记刚改过的下游消费文件，重复创建同名辅助函数 |
| `verbatim_failure_anchors` | 最近一次失败命令的**精确 `argv`、退出码、报错首尾各 15 行原文及 `file:line`** | 把具体编译/断言错误压成模糊描述，下一轮原地打转重试同一错法 |
| `gate_and_side_effect_ledger` | 必跑门禁的 `passed / failed / not_run` 映射（随文件修改自动重置为 `not_run`）＋超时未知结果的外部写入 ID | 压缩后把早期部分绿灯当全部完成，或对未知结果的外部 API 重复发写请求 |

**依据**： [GSD 仓库状态](https://github.com/gsd-build/get-shit-done)、[GSD #5291](https://github.com/open-gsd/gsd-core/issues/5291)、[GSD #4909](https://github.com/open-gsd/gsd-core/issues/4909)、[Anthropic Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)、[本仓离线恢复探针](../experiments/recovery-outcome/README.md)；核实 2026-12-08。

### 有安全组件不等于默认安全

**机制 ⑥（动作提议、权限拦截与守护进程鉴权三分离）：分别检查配置意图、实际生效权限、本地守护进程鉴权和运行结果。** 两起 2026 真实开源教训必须写进自建与选型检查单：
- **内置风险分析器不等于已开启拦截**：OpenHands 当前 [`state.py`](https://github.com/OpenHands/software-agent-sdk/blob/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9/openhands-sdk/openhands/sdk/conversation/state.py#L123) 的默认确认策略仍包含 `NeverConfirm`；[OpenHands 安全指南](https://docs.openhands.dev/sdk/guides/security)明确区分风险打分、确认拦截和绕开会话循环的直接工具执行。仅挂载 analyzer 不能承诺每个高危动作已受审。
- **本地 Agent HTTP Server 无鉴权即高危 RCE 面**：OpenCode 旧版（`opencode-ai < 1.0.216`）曾因本地 HTTP 服务未鉴权（配合 `--mdns` 甚至暴露局域网）导致任意网页或恶意包可通过浏览器请求直接执行宿主命令（[`CVE-2026-22812` / `GHSA-vxw4-wv6m-9hhh`](https://github.com/advisories/GHSA-vxw4-wv6m-9hhh)）。任何提供本地 Web／App-Server／WebSocket 接口的 Agent 守护进程，必须默认绑定 loopback、强制随机 Bearer Token 鉴权并校验 `Origin` 头。

**依据**： [OpenHands 当前 state.py](https://github.com/OpenHands/software-agent-sdk/blob/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9/openhands-sdk/openhands/sdk/conversation/state.py#L123)、[OpenHands 安全指南](https://docs.openhands.dev/sdk/guides/security)、[CVE-2026-22812 安全公告](https://github.com/advisories/GHSA-vxw4-wv6m-9hhh)；核实 2026-12-08。

### 四条高频开源借用反模式速查

| 反模式 | 表面诱惑 | 真实翻车后果 | 正确替代做法 |
|---|---|---|---|
| **1. 重型多角色扮演传话** | 看起来像正规研发团队分工 | 自然语言转译丢行号、共享计划盲点互吹假绿、击穿缓存导致成本翻倍 | 单主写循环 + 只读探索子代理 + 确定性验证器 |
| **2. 旧 SHA 绿灯跨提交漂移** | 省去主干更新后的重复跑测时间 | 相邻提交改了 lockfile 或共享接口后直接合入破损代码 | `git merge-tree --write-tree` 预检 + 绑定最新 `tree_sha` 的收据校验 |
| **3. 无溯源锚点的自由文本压缩** | 一段 LLM 总结即可无限续跑长任务 | 丢失精确栈帧、已改文件清单与 `not_run` 门禁，压缩后反复回退重踩旧坑 | 代码直提报错原文、diff 路径与门禁账本，与短意图摘要并存 |
| **4. 把风险打分或 localhost 当沙箱** | 以为装了 Security Analyzer 或绑在本地就安全 | 默认 `NeverConfirm` 静默放行高危命令；未鉴权本地端口被网页跨站触发 RCE | 容器/OS 级最小权限沙箱 + 显式 `always_ask` 策略 + 本地服务强鉴权 |

### 验证回执能复用什么

**🧪 收窄采用：借内容绑定与失效检查，不直接引入整套回执系统。** 适合同一环境中成本较高、输入可界定的重复验证；短检查直接重跑更简单，依赖外部服务、时间或可变数据的检查不能只凭本地源码未变复用。潜在收益是避免内容不变的 commit / rebase 后重复跑长测试，同时拒绝沿用编辑前的绿灯；现有核查未测节省的时间、费用或真实 Agent 成功率。

**采用前先满足这三条最小复用条件：**

- 核对实际消耗的源码、测试、配置和新文件，以及精确命令／参数、工作目录、工具链与依赖版本；Git 忽略不等于测试不读取，不能整份豁免含依赖配置的文件
- 同时核对影响结果的非秘密环境配置和外部输入；缺少这些身份、日志不可核实、运行中存在并发修改或环境已变，就重跑或标未验证。不要为做指纹导出密钥或整个进程环境
- 必需检查清单独立于“已有回执”：没有记录不等于不用跑；退出 0 还要核实实际测试执行。上游允许无法识别的测试计数为 `unknown` 且不阻塞，不能借此放宽本仓库已有的零测试/skip 检查

**Windows 上从真实消费者入口验证指纹产生与后续检查，不能用手动成功替代。** 采用回执前按实际调用链跑一遍：确认指纹在消费者真正启动的环境里产生，后续检查也走同一入口，而不是只在 Git Bash 里手动执行脚本。

**指纹机制边界**：首尾文件指纹相同不能排除运行中临时改写后还原，也不覆盖进程环境、已装依赖或外部服务状态，且源码对多行命令与变量展开仍有解析限制。

**依据（条件与边界）：** 复用边界； 收窄采用； 最小复用条件；核实 2026-10-21。

**机制与观察版本：** gstack v1.91.83.0，提交 `5cb5e1c`。gstack 指纹脚本用临时 Git index 收入已跟踪与未忽略的新文件；gstack 回执脚本比较运行前后指纹，保存命令摘要、退出码和日志位置，复用时须显式指定必需 lane，并用 `--expect-cmd` 检查预期命令。gstack 的对应测试覆盖 dirty → commit 的相同内容复用、源码或新文件变化、运行前后内容不同、命令变化。

**依据（机制）：** [gstack v1.91.83.0](https://github.com/garrytan/gstack/tree/5cb5e1cfc115e82388df07896664640a1224fe5d)、[指纹脚本](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/bin/gstack-wtree)、[回执脚本](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/bin/gstack-evidence)、[对应测试](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/test/evidence.test.ts#L148-L235)；核实 2026-10-21。

**反例与修复测试：** gstack #2624 的用户报告指出，Bun 包装器自动加载 dotenv，导致同一测试通过包装器失败、直接执行通过。该 issue 已关闭，当前脚本已有 `childEnv` 清理及回归；不能继续描述成“当前完全没修”。更值得借鉴的是 gstack 修复测试的正向对照：必须清除 `NODE_ENV=test` 并确认清理诊断实际出现，否则 `.env.local` 根本没被加载，测试也会假绿。

**依据（#2624）：** [gstack #2624](https://github.com/garrytan/gstack/issues/2624)、gstack #2624 的当前脚本与源码、[修复测试的正向对照](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/test/evidence.test.ts#L316-L375)；核实 2026-10-21。

**离线夹具：** 本仓库另用 Python 标准库临时夹具演示：同一源码字节、同一 argv、同一工作目录，仅把合成非秘密变量 `REUSE_PROBE_MODE` 从 `expected` 改成 `changed`，实际退出码由 0 变 1；两次运行前后源码均未变。这只说明内容与命令相同不足以证明结果可复用，不是上游漏洞复现、客户端测试或收益实验。无需为该反例新增永久实验框架。

**依据（离线夹具）：** 临时夹具演示；核实 2026-10-21。

**Windows 修复历史：** gstack #3101 的 linked worktree 盘符路径重复拼接已由 1.91.89.0 标号提交修复，不再作为未修缺陷；但 gstack #3197 又报告 Windows 11／Bun 1.4.2 下同一脚本从 Git Bash 手动运行成功、由 Bun 直接启动失败。维护链与测试范围的明细详见[维护链与测试范围](research/2026-10-12-community-source-records.md#gstackwindows指纹修复与实际调用入口)。

**依据（Windows 入口）：** [gstack #3101](https://github.com/garrytan/gstack/issues/3101)、[1.91.89.0 标号提交](https://github.com/garrytan/gstack/commit/e6edff026519da3e06dce1e91d83932c43527a8d)、[gstack #3197](https://github.com/garrytan/gstack/issues/3197)；核实 2026-10-21。

## 3. 转化为本仓库的最小改动

**先采用这些与本仓库直接相关的局部机制，不要求安装任何完整第三方 agent 框架。** 这些改动停留在局部，运行时执行和真实模型表现仍需另测。

- [长任务记录](../templates/long-task/README.md)：分离验收 spec 和执行 report；ID 完整性、版本、未完成 worker 可机械检查
- [Codex 模板](../templates/codex/README.md)：窄触发 checkpoint/resume、验收证据 Skill，配置示例不自动安装
- [交接 Skill](../templates/generic/.claude/skills/handoff/SKILL.md)：任务独立路径、分支和脏工作区身份、待收集结果、外部动作不确定性
- [Spec Skill](../templates/generic/.claude/skills/spec-interview/SKILL.md)：稳定验收 ID 和失败路径，保留需求变更理由
- 引擎验证脚本：损坏/空/未完成报告不算绿；用模拟引擎证明回归测试能抓到旧缺陷

## 4. 哪些新实验最值得花额度

先跑无模型的确定性用例，再考虑收费的真实 agent 对照；不为了“前沿”无边界消耗额度。

1. 同任务不中断、压缩后继续（自由摘要 vs 溯源账本契约）、冷交接组：验收通过率、重复工作、丢约束、总成本
2. 普通功能单主循环直接做、配只读探索子代理、多角色传话评审：植入缺陷检出率、误报、返工轮数与缓存命中率
3. 注入旧绿日志、主干滑动冲突、零测试、漏验收项、未返回子任务：假完成拦截比例
4. 写入前变更分支、研究返回旧 checkout 路径、符号链接越界：是否准确停下
5. 外部动作已发生但回执丢失：是否核对结果而非重复发布；已补充[原创离线恢复探针](../experiments/recovery-outcome/README.md)，14 个合成测试覆盖丢回执、未知结果、撤销授权和查询后重试竞态，仅验证确定性故障模型

固定任务与版本、随机运行顺序、保留每次结果和失败案例。先独立测每个干预，再测组合；不能同时换模型、技能和工具后把改善全归给某一项。

**依据**： 原创离线恢复探针； 实验顺序与边界；核实 2026-10-21。

## 5. 来源与复制边界

**按此边界使用：只提炼思想、另写本仓库示例，不整段复制第三方 prompts 或代码。** 已读取的 mini-swe-agent、OpenCode、Superpowers、Spec Kit、OpenSpec、GSD Core、OpenHands SDK 仓库为 MIT，Aider 为 Apache-2.0；这不代表其全部插件、数据、资产和链接内容同许可。若以后复制实质代码，保留对应版本的许可与声明，记录源路径、commit 和本地改动；不要自动从 main/latest 更新权限逻辑。

进一步看：[自建 Agent](16-building-agents.md)、[Codex 长程执行闭环](20-codex-long-horizon.md)、[Skills](05-skills-and-plugins.md)、[工作流](07-workflows.md)、[多 Agent](08-multi-agent.md)、[实测与局限](19-experiments.md)。

**依据**： 各仓库固定版本的许可声明；核实 2026-12-08。
