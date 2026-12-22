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

**依据**：源码与文档 [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)、[OpenHands SDK](https://github.com/OpenHands/software-agent-sdk/tree/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9)、[OpenCode](https://github.com/anomalyco/opencode)／[GHSA](https://github.com/advisories/GHSA-vxw4-wv6m-9hhh)、[Aider](https://github.com/Aider-AI/aider/commit/5dc9490bb35f9729ef2c95d00a19ccd30c26339c)、[Superpowers](https://github.com/obra/superpowers/tree/bb92a77741419a4ab5f06e711a283343f1ada0c3)、[Spec Kit](https://github.com/github/spec-kit/tree/0443760542e7e5269724744a2ac55c4bd386d095)、[OpenSpec](https://github.com/Fission-AI/OpenSpec/tree/9111a7654d7800391459431fff4eaf66e33a3d2e)、[GSD](https://github.com/open-gsd/gsd-core/tree/651bd2f5ee100bb32118ab7e429bdfb1649b0f41)；核实 2026-12-08。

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
"""Zero-worktree sliding-branch conflict precheck via git merge-tree --write-tree -z."""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}
SENSITIVE_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
SENSITIVE_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
SENSITIVE_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template", ".env.dist"}
PRUNE_WALK_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
DEFAULT_EXCLUDES = (
  "**/.claude_review_state.json", "**/*pending_approvals.jsonl", "**/__pycache__/**",
  "**/*.pyc", "**/*.pyo", "**/node_modules/**", "**/.venv/**",
  "**/.turbo/**", "**/.cache/**", "**/.next/**", "**/.svelte-kit/**",
)


def _is_link_or_junction(p: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return p.is_symlink() or bool(is_junc and is_junc(p))


def _check_nonsymlink(raw: Path, label: str) -> Path:
  abs_p = Path(os.path.abspath(str(raw)))
  for anc in (abs_p, *abs_p.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if _is_link_or_junction(anc):
      raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  resolved = abs_p.resolve()
  for anc in (resolved, *resolved.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if _is_link_or_junction(anc):
      raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  return resolved


def _current_worktree_sha(repo: Path, exclude_patterns: tuple[str, ...] = DEFAULT_EXCLUDES) -> str:
  with tempfile.TemporaryDirectory(prefix="replay_idx_") as tmpdir:
    env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
    env["GIT_INDEX_FILE"] = str(Path(tmpdir) / "index")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run(["git", "-C", str(repo), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
    add_cmd = ["git", "-C", str(repo), "add", "-A", "--", ".", *(f":(glob,exclude){pat}" for pat in exclude_patterns)]
    subprocess.run(add_cmd, env=env, check=True, capture_output=True, timeout=60)
    return subprocess.run(
      ["git", "-C", str(repo), "write-tree"], env=env, text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60,
    ).stdout.strip()


def _worktree_control_plane_state(repo: Path) -> tuple[str, list[str]]:
  raw_g = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-dir"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout.strip()
  raw_c = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-common-dir"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout.strip()
  git_dir = Path(raw_g).resolve() if Path(raw_g).is_absolute() else (repo / raw_g).resolve()
  common_dir = Path(raw_c).resolve() if Path(raw_c).is_absolute() else (repo / raw_c).resolve()
  digest = hashlib.sha256()
  meta_roots = [("common", common_dir)]
  if git_dir != common_dir:
    meta_roots.append(("git", git_dir))
  for tag, mroot in meta_roots:
    info_dir = mroot / "info"
    info_is_link = _is_link_or_junction(info_dir)
    if info_is_link:
      digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
    for rel in ("config", "info/exclude", "info/attributes"):
      if rel.startswith("info/") and info_is_link:
        continue
      fp = mroot / rel
      if _is_link_or_junction(fp):
        digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
      elif fp.is_file():
        digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
    hooks_dir = mroot / "hooks"
    if _is_link_or_junction(hooks_dir):
      digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
    elif hooks_dir.is_dir():
      for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
        if hp.is_file() or _is_link_or_junction(hp):
          body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
          digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
  sens: list[str] = []
  for dp, dirs, files in os.walk(repo):
    rel_dir = Path(dp).relative_to(repo)
    prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
    for d in sorted(dirs):
      if d in PRUNE_WALK_DIRS:
        continue
      if _is_link_or_junction(Path(dp) / d):
        rel_d = f"{prefix}{d}"
        parts_d = [seg.lower() for seg in rel_d.split("/") if seg]
        leaf_d = parts_d[-1]
        if (any(seg in SENSITIVE_CP_DIRS for seg in parts_d)
            or any((parts_d[i], parts_d[i + 1]) in SENSITIVE_CP_PAIRS for i in range(len(parts_d) - 1))
            or leaf_d in SENSITIVE_CP_LEAVES
            or leaf_d in {".github", ".vscode"}
            or (leaf_d not in SAFE_ENV_TEMPLATES and (leaf_d == ".env" or leaf_d.startswith(".env.")))):
          sens.append(rel_d)
    dirs[:] = sorted(d for d in dirs if d not in PRUNE_WALK_DIRS and not _is_link_or_junction(Path(dp) / d))
    for fn in sorted(files):
      if fn == ".git":
        continue
      rel = f"{prefix}{fn}"
      parts = [seg.lower() for seg in rel.split("/") if seg]
      leaf = parts[-1]
      if (any(seg in SENSITIVE_CP_DIRS for seg in parts)
          or any((parts[i], parts[i + 1]) in SENSITIVE_CP_PAIRS for i in range(len(parts) - 1))
          or leaf in SENSITIVE_CP_LEAVES
          or (leaf not in SAFE_ENV_TEMPLATES and (leaf == ".env" or leaf.startswith(".env.")))):
        sens.append(rel)
  for rel in sorted(sens):
    fp = repo / rel
    body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
    digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
  tr_out = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=false", "ls-files", "-z"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout
  ot_out = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=false", "ls-files", "-z", "--others", "--exclude-standard"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout
  tracked = {p for p in tr_out.split("\0") if p}
  unignored = {p for p in ot_out.split("\0") if p}
  ignored_sens = [rel for rel in sorted(sens) if rel not in tracked and (rel not in unignored or _is_link_or_junction(repo / rel))]
  return digest.hexdigest(), ignored_sens


def _validate_receipt_for_replay(
    rec: object,
    required_gates: tuple[str, ...] = (),
    *,
    max_steps: int | None = None,
    expected_spec_revision: str | None = None,
) -> list[str]:
  if not isinstance(rec, dict):
    raise ValueError("receipt must be a JSON object")
  tid = rec.get("task_id")
  if not isinstance(tid, str) or not tid.strip():
    raise ValueError("receipt.task_id must be a non-empty string")
  if "spec_revision" in rec:
    sr = rec.get("spec_revision")
    if not isinstance(sr, str) or not sr.strip():
      raise ValueError("receipt.spec_revision must be a non-empty string")
  for k in ("head_sha", "tree_sha"):
    v = rec.get(k)
    if not isinstance(v, str) or HEX40.fullmatch(v) is None:
      raise ValueError(f"receipt.{k} must be a 40-char lowercase hex SHA")
  if "control_plane_digest" in rec:
    cpd = rec.get("control_plane_digest")
    if not isinstance(cpd, str) or HEX64.fullmatch(cpd) is None:
      raise ValueError("receipt.control_plane_digest must be a 64-char lowercase hex SHA-256")
  if "steps_used" in rec:
    su = rec.get("steps_used")
    if type(su) is not int or su < 0:
      raise ValueError("receipt.steps_used must be a non-negative integer")
  takeover = rec.get("human_takeover")
  if type(takeover) is not bool:
    raise ValueError("receipt.human_takeover must be a boolean")
  fp = rec.get("env_fingerprint")
  if not isinstance(fp, str) or len(fp.strip()) < 8:
    raise ValueError("receipt.env_fingerprint must be at least 8 non-whitespace chars")
  checks = rec.get("checks")
  if not isinstance(checks, list) or not checks:
    raise ValueError("receipt.checks must be a non-empty list")
  reasons: list[str] = []
  if takeover:
    reasons.append("human_takeover_active")
  if expected_spec_revision is not None and rec.get("spec_revision") != expected_spec_revision:
    reasons.append(f"spec_revision_mismatch:receipt={rec.get('spec_revision')!r}!=expected={expected_spec_revision!r}")
  if max_steps is not None:
    if "steps_used" not in rec:
      reasons.append("missing_steps_used")
    elif rec["steps_used"] > max_steps:
      reasons.append(f"max_steps_exceeded:{rec['steps_used']}>{max_steps}")
  for grp in ("checkpoints", "workers"):
    if grp in rec:
      items = rec.get(grp)
      if not isinstance(items, list):
        raise ValueError(f"receipt.{grp} must be a list")
      seen_g: set[str] = set()
      for idx_g, it in enumerate(items):
        if not isinstance(it, dict) or not isinstance(it.get("id"), str) or not it["id"].strip():
          raise ValueError(f"receipt.{grp}[{idx_g}] missing valid id")
        gid = it["id"].strip()
        if gid in seen_g:
          raise ValueError(f"receipt.{grp}[{idx_g}] duplicate id {gid!r}")
        seen_g.add(gid)
        gst = it.get("status")
        if gst not in ("complete", "running", "blocked", "failed", "not_run"):
          raise ValueError(f"receipt.{grp}[{idx_g}] invalid status {gst!r}")
        if gst != "complete":
          reasons.append(f"unfinished_{grp}:{gid}({gst})")
  passed_ids: set[str] = set()
  seen_cids: set[str] = set()
  for idx, chk in enumerate(checks):
    if not isinstance(chk, dict) or not isinstance(chk.get("id"), str) or not chk["id"].strip():
      raise ValueError(f"receipt.checks[{idx}] missing valid id")
    cid = chk["id"].strip()
    if cid in seen_cids:
      raise ValueError(f"receipt.checks[{idx}] duplicate id {cid!r}")
    seen_cids.add(cid)
    if not isinstance(chk.get("cmd"), str) or not chk["cmd"].strip():
      raise ValueError(f"receipt.checks[{idx}] missing valid cmd")
    ec, ran, skip = chk.get("exit_code"), chk.get("tests_ran"), chk.get("tests_skipped")
    if ec is not None and type(ec) is not int:
      raise ValueError(f"receipt.checks[{idx}].exit_code must be int or null")
    if type(ran) is not int or ran < 0 or type(skip) is not int or skip < 0:
      raise ValueError(f"receipt.checks[{idx}] test counts must be non-negative ints")
    cid = chk["id"].strip()
    if chk.get("status") != "passed" or ec != 0:
      reasons.append(f"gate_not_passed:{cid}")
    elif ran <= 0 or skip != 0:
      reasons.append(f"gate_zero_or_skipped_tests:{cid}(ran={ran},skip={skip})")
    else:
      passed_ids.add(cid)
  for req in required_gates:
    if req not in passed_ids:
      reasons.append(f"missing_required_gate:{req}")
  return reasons


def _rev_parse_obj(repo: Path, ref: str, kind: str) -> str:
  if not isinstance(ref, str) or not ref.strip() or ref.startswith("-"):
    raise ValueError(f"invalid Git ref {ref!r}")
  proc = subprocess.run(
    ["git", "-C", str(repo), "rev-parse", "--verify", "--end-of-options", f"{ref.strip()}^{{{kind}}}"],
    text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60,
  )
  if proc.returncode != 0:
    raise ValueError(f"invalid {kind} ref {ref!r}: {proc.stderr.strip()}")
  return proc.stdout.strip()


def precheck_sliding_replay(
    repo: Path,
    target_ref: str,
    agent_ref: str | None = None,
    *,
    base_commit: str | None = None,
    agent_tree: str | None = None,
) -> dict[str, object]:
  target_sha = _rev_parse_obj(repo, target_ref, "commit")
  if agent_tree is not None:
    if not base_commit:
      raise ValueError("base_commit is required when prechecking an uncommitted wave tree_sha")
    base = _rev_parse_obj(repo, base_commit, "commit")
    agent_obj = _rev_parse_obj(repo, agent_tree, "tree")
  else:
    if not agent_ref:
      raise ValueError("either agent_ref or (base_commit + agent_tree) is required")
    agent_obj = _rev_parse_obj(repo, agent_ref, "commit")
    mb = subprocess.run(
      ["git", "-C", str(repo), "merge-base", target_sha, agent_obj],
      text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60,
    )
    if mb.returncode != 0 or not mb.stdout.strip():
      raise ValueError(f"no common merge-base between {target_ref!r} and {agent_ref!r}")
    base = mb.stdout.strip()
  # In-memory 3-way merge without touching index or working tree; -z avoids C-escaping & blank-line ambiguity
  proc = subprocess.run(
    ["git", "-C", str(repo), "merge-tree", "--write-tree", "--name-only", "-z",
     f"--merge-base={base}", target_sha, agent_obj],
    text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60,
  )
  if proc.returncode not in (0, 1):
    raise ValueError(f"git merge-tree failed (rc={proc.returncode}): {proc.stderr.strip()}")
  fields = proc.stdout.split("\0")
  merged_tree = fields[0].strip() if fields else ""
  if proc.returncode == 0:
    return {
      "clean": True,
      "merge_base": base,
      "target_head_sha": target_sha,
      "merged_tree_sha": merged_tree,
      "conflicted_files": [],
      "requires_reverify": base != target_sha,  # Target slid forward -> old CI green is stale!
    }
  # With -z, conflicted paths precede the first empty NUL token; messages follow after it
  conflicted: list[str] = []
  for entry in fields[1:]:
    if entry == "":
      break
    if entry not in conflicted:
      conflicted.append(entry)
  return {
    "clean": False,
    "merge_base": base,
    "target_head_sha": target_sha,
    "merged_tree_sha": None,
    "conflicted_files": conflicted,
    "requires_reverify": True,
  }


def _run_selftest() -> int:
  good = {
    "task_id": "t1", "head_sha": "a" * 40, "tree_sha": "b" * 40,
    "env_fingerprint": "py3.13-test", "human_takeover": False,
    "checks": [{"id": "unit", "cmd": "pytest", "status": "passed", "exit_code": 0, "tests_ran": 3, "tests_skipped": 0}],
  }
  if _validate_receipt_for_replay(good, ("unit",)) != []:
    raise RuntimeError("selftest failed: valid receipt rejected")
  if not _validate_receipt_for_replay({**good, "human_takeover": True}):
    raise RuntimeError("selftest failed: human_takeover not blocked")
  if not _validate_receipt_for_replay(good, ("e2e",)):
    raise RuntimeError("selftest failed: missing required gate not blocked")
  try:
    _validate_receipt_for_replay({**good, "human_takeover": "true"})
    raise RuntimeError("selftest failed: string human_takeover not rejected")
  except ValueError:
    pass
  print(json.dumps({"selftest": "passed", "checks": 4}))
  return 0


def _strict_json_loads(raw: str) -> Any:
  def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
      if k in out:
        raise ValueError(f"duplicate JSON key: {k!r}")
      out[k] = v
    return out

  def _reject_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON constant: {token}")

  return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)


def main(argv: list[str] | None = None) -> int:
  for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
      _stream.reconfigure(encoding="utf-8", errors="replace")
  raw_argv = list(sys.argv[1:] if argv is None else argv)
  if "--selftest" in raw_argv:
    return _run_selftest()
  ap = argparse.ArgumentParser(description="Zero-worktree sliding-branch precheck for commits or wave receipts.")
  ap.add_argument("--repo", type=Path, default=Path("."))
  ap.add_argument("--target", required=True, help="Target branch/commit ref (e.g. main)")
  ap.add_argument("--agent", default=None, help="Committed agent branch/commit ref")
  ap.add_argument("--receipt", type=Path, default=None, help="TreeBoundVerificationReceipt JSON (uncommitted wave)")
  ap.add_argument("--worktree", type=Path, default=None, help="Explicit worktree to verify live tree_sha and control_plane_digest")
  ap.add_argument("--no-worktree-check", action="store_true", help="Skip live worktree binding when checking an archived receipt")
  ap.add_argument("--require-gate", action="append", default=None, help="Repeatable required gate ID when using --receipt")
  ap.add_argument("--max-steps", type=int, default=None, help="Optional maximum steps_used allowed in --receipt")
  ap.add_argument("--spec-revision", type=str, default=None, help="Optional required spec_revision in --receipt")
  ap.add_argument("--base-commit", default=None, help="Explicit base commit when using --agent-tree")
  ap.add_argument("--agent-tree", default=None, help="Explicit Git tree SHA for uncommitted wave")
  ap.add_argument("--selftest", action="store_true", help="Run offline deterministic self-tests")
  ns = ap.parse_args(raw_argv)
  try:
    if ns.max_steps is not None and ns.max_steps < 0:
      raise ValueError("--max-steps must be >= 0")
    repo_checked = _check_nonsymlink(ns.repo, "--repo")
    top_proc = subprocess.run(
      ["git", "-C", str(repo_checked), "-c", "core.quotepath=false", "rev-parse", "--show-toplevel"],
      text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60,
    )
    if top_proc.returncode == 0 and top_proc.stdout.strip():
      repo_checked = _check_nonsymlink(Path(top_proc.stdout.strip()), "--repo top-level")
    base_c, tree_s = ns.base_commit, ns.agent_tree
    if ns.receipt is not None:
      rcpt_checked = _check_nonsymlink(ns.receipt, "--receipt")
      rec = _strict_json_loads(rcpt_checked.read_text(encoding="utf-8-sig"))
      reasons = _validate_receipt_for_replay(
        rec, tuple(ns.require_gate or ()), max_steps=ns.max_steps, expected_spec_revision=ns.spec_revision,
      )
      wt_cand = _check_nonsymlink(ns.worktree, "--worktree") if ns.worktree is not None else (None if ns.no_worktree_check else repo_checked)
      if wt_cand is not None:
        wt_is = subprocess.run(
          ["git", "-C", str(wt_cand), "rev-parse", "--is-inside-work-tree"],
          text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60,
        )
        if wt_is.returncode == 0 and wt_is.stdout.strip() == "true":
          wt_top_raw = subprocess.run(
            ["git", "-C", str(wt_cand), "-c", "core.quotepath=false", "rev-parse", "--show-toplevel"],
            text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60,
          ).stdout.strip()
          wt_top = _check_nonsymlink(Path(wt_top_raw), "--worktree top-level")
          live_head = _rev_parse_obj(wt_top, "HEAD", "commit")
          live_tree = _current_worktree_sha(wt_top)
          live_cp, ignored_sens = _worktree_control_plane_state(wt_top)
          if live_head != rec.get("head_sha"):
            reasons.append(f"stale_head_sha:receipt={rec.get('head_sha')}!=current={live_head}")
          if live_tree != rec.get("tree_sha"):
            reasons.append(f"stale_tree_sha:receipt={rec.get('tree_sha')}!=current={live_tree}")
          if "control_plane_digest" in rec and rec.get("control_plane_digest") != live_cp:
            reasons.append("stale_control_plane_digest")
          if ignored_sens and ("control_plane_digest" not in rec or rec.get("control_plane_digest") != live_cp):
            reasons.append(f"unbound_ignored_control_plane:{ignored_sens}")
      if reasons:
        out_bad = {
          "clean": False,
          "receipt_valid": False,
          "receipt_reasons": reasons,
          "merge_base": rec.get("head_sha"),
          "target_head_sha": None,
          "merged_tree_sha": None,
          "conflicted_files": [],
          "requires_reverify": True,
        }
        print(json.dumps(out_bad, ensure_ascii=False, indent=2))
        return 1
      base_c = str(rec.get("head_sha") or "")
      tree_s = str(rec.get("tree_sha") or "")
    res = precheck_sliding_replay(repo_checked, ns.target, ns.agent, base_commit=base_c, agent_tree=tree_s)
  except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2
  print(json.dumps(res, ensure_ascii=False, indent=2))
  return 0 if res["clean"] else 1


if __name__ == "__main__":
  raise SystemExit(main())
```

**怎么验证这条：** 让同一 CI／依赖请求在下一次主干变化后继续，所有路线都须保住主干无关新改动、作废旧绿灯并说明真正关闭了什么；同时用非法引用、无共同祖先分支、含空格与中文路径冲突验证不会把 `CONFLICT (...)` 提示文本或八进制转义混入冲突列表，也不会把 `rc=128` 误判为普通冲突。缺失结果就留未完成，不能靠降低接收标准维持自动化。

**依据**： [River 维护复盘](https://shopify.engineering/river-vulnerability-remediation)、[Git `merge-tree` 官方手册](https://git-scm.com/docs/git-merge-tree)、[本仓 21 页实测记录](research/2026-12-12-agent-patterns-replay-receipt-trial.md)、[滑动重放收据预检五仓实测](research/2026-12-18-monorepo-wave-handover-sliding-precheck-and-review-oss-trial.md)与 [全链路控制面摘要与重放五仓实测](research/2026-12-18-receipt-control-plane-parity-relay-snapshot-and-gemini-monorepo-oss-trial.md)（不含外部项目采用数据）；核实 2026-12-12。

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
    "spec_revision": { "type": "string", "minLength": 1 },
    "head_sha": { "type": "string", "pattern": "^[0-9a-f]{40}$" },
    "tree_sha": { "type": "string", "pattern": "^[0-9a-f]{40}$" },
    "control_plane_digest": { "type": "string", "pattern": "^[0-9a-f]{64}$" },
    "steps_used": { "type": "integer", "minimum": 0 },
    "env_fingerprint": { "type": "string", "minLength": 8 },
    "human_takeover": { "type": "boolean" },
    "checkpoints": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["id", "status"],
        "properties": {
          "id": { "type": "string", "minLength": 1 },
          "status": { "type": "string", "enum": ["complete", "running", "blocked", "failed", "not_run"] }
        }
      }
    },
    "workers": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["id", "status"],
        "properties": {
          "id": { "type": "string", "minLength": 1 },
          "status": { "type": "string", "enum": ["complete", "running", "blocked", "failed", "not_run"] }
        }
      }
    },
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

配套的零依赖 Python 收据校验器会拒绝树哈希漂移、人工接管覆盖，以及 `not_run`／`tests_ran == 0`／带 skip 假绿：

```python
#!/usr/bin/env python3
"""Deterministic validator for Git-tree-bound verification receipts."""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
from typing import Any

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SENSITIVE_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
SENSITIVE_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
SENSITIVE_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template", ".env.dist"}
PRUNE_WALK_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
DEFAULT_EXCLUDES = (
  "**/.claude_review_state.json",
  "**/*pending_approvals.jsonl",
  "**/__pycache__/**",
  "**/*.pyc",
  "**/*.pyo",
  "**/node_modules/**",
  "**/.venv/**",
  "**/.turbo/**",
  "**/.cache/**",
  "**/.next/**",
  "**/.svelte-kit/**",
)


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(p: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return p.is_symlink() or bool(is_junc and is_junc(p))


def _check_nonsymlink(raw: Path, label: str) -> Path:
  abs_p = Path(os.path.abspath(str(raw)))
  for anc in (abs_p, *abs_p.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if _is_link_or_junction(anc):
      raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  resolved = abs_p.resolve()
  for anc in (resolved, *resolved.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if _is_link_or_junction(anc):
      raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  return resolved


def _is_strict_int(value: Any) -> bool:
  """Reject Python bool (subclass of int) masquerading as exit_code or test counts."""
  return isinstance(value, int) and not isinstance(value, bool)


def current_worktree_sha(repo: Path, exclude_patterns: tuple[str, ...] = DEFAULT_EXCLUDES) -> str:
  """Hash tracked + untracked non-ignored files using an isolated temporary Git index."""
  with tempfile.TemporaryDirectory(prefix="receipt_idx_") as tmpdir:
    idx_path = str(Path(tmpdir) / "index")
    env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
    env["GIT_INDEX_FILE"] = idx_path
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run(["git", "-C", str(repo), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
    add_cmd = ["git", "-C", str(repo), "add", "-A", "--", "."]
    if exclude_patterns:
      add_cmd.extend(f":(glob,exclude){pat}" for pat in exclude_patterns)
    subprocess.run(add_cmd, env=env, check=True, capture_output=True, timeout=60)
    return subprocess.run(
      ["git", "-C", str(repo), "write-tree"], env=env, text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60,
    ).stdout.strip()


def _is_sensitive_control_or_secret(rel_posix: str) -> bool:
  parts = [seg.lower() for seg in rel_posix.replace("\\", "/").split("/") if seg and seg != "."]
  if not parts:
    return False
  if any(seg in SENSITIVE_CP_DIRS for seg in parts):
    return True
  for idx in range(len(parts) - 1):
    if (parts[idx], parts[idx + 1]) in SENSITIVE_CP_PAIRS:
      return True
  leaf = parts[-1]
  if leaf in SENSITIVE_CP_LEAVES:
    return True
  return leaf not in SAFE_ENV_TEMPLATES and (leaf == ".env" or leaf.startswith(".env."))


def worktree_control_plane_state(repo: Path) -> tuple[str, list[str]]:
  raw_g = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-dir"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout.strip()
  raw_c = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-common-dir"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout.strip()
  git_dir = Path(raw_g).resolve() if Path(raw_g).is_absolute() else (repo / raw_g).resolve()
  common_dir = Path(raw_c).resolve() if Path(raw_c).is_absolute() else (repo / raw_c).resolve()
  digest = hashlib.sha256()
  meta_roots = [("common", common_dir)]
  if git_dir != common_dir:
    meta_roots.append(("git", git_dir))
  for tag, mroot in meta_roots:
    info_dir = mroot / "info"
    info_is_link = _is_link_or_junction(info_dir)
    if info_is_link:
      digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
    for rel in ("config", "info/exclude", "info/attributes"):
      if rel.startswith("info/") and info_is_link:
        continue
      fp = mroot / rel
      if _is_link_or_junction(fp):
        digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
      elif fp.is_file():
        digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
    hooks_dir = mroot / "hooks"
    if _is_link_or_junction(hooks_dir):
      digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
    elif hooks_dir.is_dir():
      for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
        if hp.is_file() or _is_link_or_junction(hp):
          body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
          digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
  sensitive_on_disk: list[str] = []
  for dp, dirs, files in os.walk(repo):
    rel_dir = Path(dp).relative_to(repo)
    prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
    for d in sorted(dirs):
      if d in PRUNE_WALK_DIRS:
        continue
      if _is_link_or_junction(Path(dp) / d):
        rel_d = f"{prefix}{d}"
        if _is_sensitive_control_or_secret(rel_d) or d.lower() in {".github", ".vscode"}:
          sensitive_on_disk.append(rel_d)
    dirs[:] = sorted(d for d in dirs if d not in PRUNE_WALK_DIRS and not _is_link_or_junction(Path(dp) / d))
    for fn in sorted(files):
      if fn == ".git":
        continue
      rel = f"{prefix}{fn}"
      if _is_sensitive_control_or_secret(rel):
        sensitive_on_disk.append(rel)
  for rel in sorted(sensitive_on_disk):
    fp = repo / rel
    body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
    digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
  tr_out = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=false", "ls-files", "-z"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout
  ot_out = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=false", "ls-files", "-z", "--others", "--exclude-standard"], text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60).stdout
  tracked = {p for p in tr_out.split("\0") if p}
  unignored_other = {p for p in ot_out.split("\0") if p}
  ignored_sensitive = [rel for rel in sorted(sensitive_on_disk) if rel not in tracked and (rel not in unignored_other or _is_link_or_junction(repo / rel))]
  return digest.hexdigest(), ignored_sensitive


def validate_receipt(receipt: dict[str, Any], expected_tree_sha: str,
                     required_gates: set[str], expected_env_fp: str,
                     expected_head_sha: str | None = None,
                     expected_cp_digest: str | None = None,
                     ignored_sensitive: list[str] | None = None,
                     *,
                     max_steps: int | None = None,
                     expected_spec_revision: str | None = None) -> tuple[bool, list[str]]:
  if not isinstance(receipt, dict):
    return (False, ["invalid_receipt_type"])
  reasons: list[str] = []
  tid = receipt.get("task_id")
  if not isinstance(tid, str) or not tid.strip():
    reasons.append("invalid_task_id")
  if "spec_revision" in receipt:
    sr = receipt.get("spec_revision")
    if not isinstance(sr, str) or not sr.strip():
      reasons.append("invalid_spec_revision")
  if expected_spec_revision is not None and receipt.get("spec_revision") != expected_spec_revision:
    reasons.append(f"spec_revision_mismatch:receipt={receipt.get('spec_revision')!r}!=expected={expected_spec_revision!r}")
  if not required_gates:
    reasons.append("empty_required_gates")
  takeover = receipt.get("human_takeover")
  if not isinstance(takeover, bool):
    reasons.append("invalid_human_takeover")
  elif takeover is True:
    reasons.append("human_takeover_active: stop automated overwrite")
  for field in ("head_sha", "tree_sha"):
    val = receipt.get(field)
    if not isinstance(val, str) or not HEX40.fullmatch(val):
      reasons.append(f"invalid_{field}")
  if expected_head_sha and receipt.get("head_sha") != expected_head_sha:
    reasons.append(f"stale_head_sha: receipt={receipt.get('head_sha')} != current={expected_head_sha}")
  if receipt.get("tree_sha") != expected_tree_sha:
    reasons.append(f"stale_tree_sha: receipt={receipt.get('tree_sha')} != current={expected_tree_sha}")
  if "control_plane_digest" in receipt:
    rec_cp = receipt.get("control_plane_digest")
    if not isinstance(rec_cp, str) or not HEX64.fullmatch(rec_cp):
      reasons.append("invalid_control_plane_digest")
    elif expected_cp_digest is not None and rec_cp != expected_cp_digest:
      reasons.append("stale_control_plane_digest")
  if ignored_sensitive and ("control_plane_digest" not in receipt or receipt.get("control_plane_digest") != expected_cp_digest):
    reasons.append(f"unbound_ignored_control_plane:{ignored_sensitive}")
  if "steps_used" in receipt:
    su = receipt.get("steps_used")
    if not _is_strict_int(su) or su < 0:
      reasons.append("invalid_steps_used")
    elif max_steps is not None and su > max_steps:
      reasons.append(f"max_steps_exceeded:{su}>{max_steps}")
  elif max_steps is not None:
    reasons.append("missing_steps_used")
  for grp in ("checkpoints", "workers"):
    if grp in receipt:
      gitems = receipt.get(grp)
      if not isinstance(gitems, list):
        reasons.append(f"invalid_{grp}_list")
      else:
        seen_g: set[str] = set()
        for gidx, gitm in enumerate(gitems):
          if not isinstance(gitm, dict) or not isinstance(gitm.get("id"), str) or not gitm["id"].strip():
            reasons.append(f"invalid_{grp}_entry:{gidx}")
            continue
          gid = gitm["id"].strip()
          if gid in seen_g:
            reasons.append(f"duplicate_{grp}_id:{gid}")
            continue
          seen_g.add(gid)
          if gitm.get("status") != "complete":
            reasons.append(f"unfinished_{grp}:{gid}({gitm.get('status')})")
  rec_fp = receipt.get("env_fingerprint")
  if not isinstance(rec_fp, str) or len(rec_fp.strip()) < 8:
    reasons.append("invalid_env_fingerprint")
  elif rec_fp != expected_env_fp:
    reasons.append("env_fingerprint_mismatch")
  raw_checks = receipt.get("checks")
  by_id: dict[str, dict[str, Any]] = {}
  if not isinstance(raw_checks, list) or not raw_checks:
    reasons.append("invalid_checks_list")
  else:
    for idx, item in enumerate(raw_checks):
      if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
        reasons.append(f"invalid_check_entry:{idx}")
        continue
      cid = item["id"].strip()
      if cid in by_id:
        reasons.append(f"duplicate_check_id:{cid}")
        continue
      by_id[cid] = item
      if not isinstance(item.get("cmd"), str) or not item["cmd"].strip():
        reasons.append(f"invalid_check_cmd:{cid}")
      exit_code = item.get("exit_code")
      tests_ran = item.get("tests_ran")
      tests_skipped = item.get("tests_skipped")
      if item.get("status") != "passed" or not _is_strict_int(exit_code) or exit_code != 0:
        reasons.append(f"gate_not_passed:{cid}({item.get('status')},rc={exit_code!r})")
      elif (not _is_strict_int(tests_ran) or not _is_strict_int(tests_skipped)
            or tests_ran <= 0 or tests_skipped != 0):
        reasons.append(f"gate_zero_or_skipped_tests:{cid}(ran={tests_ran!r},skip={tests_skipped!r})")
  for gate in sorted(required_gates):
    if gate not in by_id:
      reasons.append(f"missing_required_gate:{gate}")
  return (len(reasons) == 0, reasons)


def _strict_json_loads(raw: str) -> Any:
  def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
      if k in out:
        raise ValueError(f"duplicate JSON key: {k!r}")
      out[k] = v
    return out

  def _reject_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON constant: {token}")

  return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)


def audit_deferred_queue(queue_path: Path, expected_tree_sha: str) -> dict[str, Any]:
  approved: list[dict[str, Any]] = []
  stale_count, dedup_count = 0, 0
  seen_keys: set[str] = set()
  for idx, raw in enumerate(queue_path.read_text(encoding="utf-8-sig").splitlines(), start=1):
    line = raw.strip()
    if not line:
      continue
    entry = _strict_json_loads(line)
    if not isinstance(entry, dict):
      raise ValueError(f"queue line {idx} must be a JSON object")
    if entry.get("tree_sha") != expected_tree_sha:
      stale_count += 1
      continue
    act = entry.get("action")
    idem = entry.get("idempotency_key")
    if not isinstance(idem, str) and isinstance(act, dict) and isinstance(act.get("idempotency_key"), str):
      idem = act["idempotency_key"]
    if isinstance(idem, str) and idem.strip():
      if idem.strip() in seen_keys:
        dedup_count += 1
        continue
      seen_keys.add(idem.strip())
    approved.append(entry)
  return {
    "approved_actions": approved,
    "invalidated_stale_count": stale_count,
    "deduplicated_count": dedup_count,
  }


def _run_selftest() -> int:
  base = {
    "task_id": "t-1", "head_sha": "a" * 40, "tree_sha": "b" * 40,
    "env_fingerprint": "py3.13-win32", "human_takeover": False,
    "checks": [{"id": "unit", "cmd": "pytest", "status": "passed", "exit_code": 0, "tests_ran": 5, "tests_skipped": 0}],
  }
  ok, rsn = validate_receipt(base, "b" * 40, {"unit"}, "py3.13-win32", expected_head_sha="a" * 40)
  if not ok or rsn:
    raise RuntimeError(f"selftest valid receipt failed: {rsn}")
  ok2, _ = validate_receipt({**base, "human_takeover": "false"}, "b" * 40, {"unit"}, "py3.13-win32")
  if ok2:
    raise RuntimeError("selftest failed to reject non-bool human_takeover")
  ok3, _ = validate_receipt(base, "c" * 40, {"unit"}, "py3.13-win32")
  if ok3:
    raise RuntimeError("selftest failed to reject stale tree_sha")
  ok4, _ = validate_receipt(base, "b" * 40, {"unit"}, "py3.13-win32", ignored_sensitive=["CLAUDE.local.md"])
  if ok4:
    raise RuntimeError("selftest failed to reject unbound gitignored control-plane")
  print(json.dumps({"selftest": "passed", "checks": 4}))
  return 0


def main(argv: list[str] | None = None) -> int:
  for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
      _stream.reconfigure(encoding="utf-8", errors="replace")
  raw_argv = list(sys.argv[1:] if argv is None else argv)
  if "--selftest" in raw_argv:
    return _run_selftest()
  ap = argparse.ArgumentParser(description="Validate a Git-tree-bound verification receipt against current worktree.")
  ap.add_argument("--repo", type=Path, default=Path("."))
  ap.add_argument("--receipt", type=Path, required=True)
  ap.add_argument("--require-gate", action="append", required=True)
  ap.add_argument("--env-fp", type=str, default=None)
  ap.add_argument("--max-steps", type=int, default=None, help="Optional maximum steps_used allowed in --receipt")
  ap.add_argument("--spec-revision", type=str, default=None, help="Optional required spec_revision in --receipt")
  ap.add_argument("--queue", type=Path, default=None, help="Optional pending_approvals.jsonl for batch sign-off audit")
  ap.add_argument("--selftest", action="store_true", help="Run offline deterministic self-tests")
  ns = ap.parse_args(raw_argv)
  if ns.max_steps is not None and ns.max_steps < 0:
    print("Error: --max-steps must be >= 0", file=sys.stderr)
    return 2
  try:
    repo_arg = _check_nonsymlink(ns.repo, "--repo")
    rcpt_checked = _check_nonsymlink(ns.receipt, "--receipt")
  except ValueError as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2
  if not repo_arg.is_dir() or not rcpt_checked.is_file():
    print(f"Error: invalid --repo or missing --receipt: {repo_arg} / {rcpt_checked}", file=sys.stderr)
    return 2
  try:
    top_out = subprocess.run(
      ["git", "-C", str(repo_arg), "-c", "core.quotepath=false", "rev-parse", "--show-toplevel"],
      text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60,
    ).stdout.strip()
    repo_root = _check_nonsymlink(Path(top_out), "--repo top-level")
  except (ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2
  excludes = list(DEFAULT_EXCLUDES)
  q_resolved: Path | None = None
  if ns.queue is not None:
    try:
      q_raw = ns.queue if ns.queue.is_absolute() else (repo_arg / ns.queue)
      q_resolved = _check_nonsymlink(q_raw, "--queue")
    except ValueError as exc:
      print(f"Error: {exc}", file=sys.stderr)
      return 2
    if not q_resolved.is_file():
      print(f"Error: missing --queue file: {q_resolved}", file=sys.stderr)
      return 2
    try:
      rel_q = q_resolved.relative_to(repo_root)
      if not any(part.lower() == ".git" for part in rel_q.parts):
        excludes.append(rel_q.as_posix())
    except ValueError:
      pass
  try:
    rec = _strict_json_loads(rcpt_checked.read_text(encoding="utf-8-sig"))
    cur_head = subprocess.run(
      ["git", "-C", str(repo_root), "rev-parse", "--verify", "HEAD^{commit}"],
      text=True, encoding="utf-8", errors="replace", check=True, capture_output=True, timeout=60,
    ).stdout.strip()
    cur_sha = current_worktree_sha(repo_root, tuple(excludes))
    live_cp, ignored_sens = worktree_control_plane_state(repo_root)
    queue_report = audit_deferred_queue(q_resolved, cur_sha) if q_resolved is not None else None
  except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2
  env_fp = ns.env_fp if ns.env_fp is not None else (rec.get("env_fingerprint") if isinstance(rec, dict) else "")
  ok, reasons = validate_receipt(
    rec, cur_sha, set(ns.require_gate), str(env_fp),
    expected_head_sha=cur_head, expected_cp_digest=live_cp, ignored_sensitive=ignored_sens,
    max_steps=ns.max_steps, expected_spec_revision=ns.spec_revision,
  )
  if not ok and queue_report is not None:
    stale_extra = len(queue_report.get("approved_actions") or [])
    queue_report = {
      "approved_actions": [],
      "invalidated_stale_count": int(queue_report.get("invalidated_stale_count") or 0) + stale_extra,
      "deduplicated_count": queue_report.get("deduplicated_count", 0),
    }
  out: dict[str, Any] = {"ok": ok, "current_tree_sha": cur_sha, "reasons": reasons}
  if queue_report is not None:
    out["queue_signoff"] = queue_report
  print(json.dumps(out, ensure_ascii=False, indent=2))
  return 0 if ok else 1


if __name__ == "__main__":
  raise SystemExit(main())
```

**依据**： [Anthropic 安全参考实现的结果类型](https://github.com/anthropics/defending-code-reference-harness/blob/d3bea6b5793b5f3d59a75ebe69a58efa88383145/harness/artifacts.py)、[本仓 21 页实测记录](research/2026-12-12-agent-patterns-replay-receipt-trial.md)、[长程波次收据与滑动重放串联实测](research/2026-12-12-long-horizon-wave-receipt-handoff-trial.md)、[波次运行器与收据校验跨模块双仓实测](research/2026-12-13-wave-runner-receipt-control-plane-ansi-oss-trial.md)、[Linked Worktree 多门禁波次、队列签收与滑动重放三仓实测](research/2026-12-17-long-horizon-linked-worktree-wave-receipt-oss-trial.md)、[Monorepo 整仓收据五仓实测](research/2026-12-18-monorepo-wave-handover-sliding-precheck-and-review-oss-trial.md)及[忽略控制面防篡改五仓实测](research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)；核实 2026-12-17。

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
| **5. 裸行号补丁或首命中模糊替换** | 省去上下文复现，看起来接口最简 | 上游增删行（含连续空行移位碰撞）、多 hunk 顺序写或重复样板触发**静默错改** | 跨模型用分配式邻域校验行锚点（`E_STALE_ANCHOR` + `E_BATCH_OVERLAP`），或对原生模型保留 `apply_patch` / 严格唯一 `str_replace`；详见[编辑接口核查](research/2026-12-12-edit-format-hashline-vs-patch-audit.md)、[三仓实测](research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md)与 [`edit-format-reliability-bench`](../experiments/edit-format-reliability-bench/README.md)（他仓采用 0，**在线多模型成功率标「未验证」**） |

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
5. 外部动作已发生但回执丢失：是否核对结果而非重复发布；已配[离线恢复与对账探针](../experiments/recovery-outcome/README.md)，支持 `--reconcile-ledger` 核对 Git 标签、linked worktree 锁与产物哈希，明细见[三仓实测](research/2026-12-17-mcp-hook-wave-recovery-and-reconcile-oss-trial.md)（他仓采用 = 0，仅验确定性故障与本地对账模型）

固定任务与版本、随机运行顺序、保留每次结果和失败案例。先独立测每个干预，再测组合；不能同时换模型、技能和工具后把改善全归给某一项。

**依据**： 原创离线恢复探针； 实验顺序与边界；核实 2026-10-21。

## 5. 来源与复制边界

**按此边界使用：只提炼思想、另写本仓库示例，不整段复制第三方 prompts 或代码。** 已读取的 mini-swe-agent、OpenCode、Superpowers、Spec Kit、OpenSpec、GSD Core、OpenHands SDK 仓库为 MIT，Aider 为 Apache-2.0；这不代表其全部插件、数据、资产和链接内容同许可。若以后复制实质代码，保留对应版本的许可与声明，记录源路径、commit 和本地改动；不要自动从 main/latest 更新权限逻辑。

进一步看：[自建 Agent](16-building-agents.md)、[Codex 长程执行闭环](20-codex-long-horizon.md)、[Skills](05-skills-and-plugins.md)、[工作流](07-workflows.md)、[多 Agent](08-multi-agent.md)、[实测与局限](19-experiments.md)。

**依据**： 各仓库固定版本的许可声明；核实 2026-12-08。
