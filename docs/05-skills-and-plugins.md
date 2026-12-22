# 05 · Agent Skills 与插件

<a id="30-秒结论"></a>

## 先做什么

**第一步先盘点现有资源：资料、模板或生成器够用就沿用；只有缺执行顺序、领域配方或产品质量依据时再试窄 Skill；要共同分发多个组件才打包成插件。** 按实际任务结果决定保留或撤回，不按安装量或市场数量选择。

| 你的情况 | 做法 | 保留或撤回条件 |
|---|---|---|
| 已有资料、模板或生成器够用 | ✅ 先沿用 | 模型升级后重查原来补的缺口；直接资料已稳定交付时，撤去重复 Skill，不重建同一套流程。 |
| 缺执行顺序、领域配方或产品质量依据 | 🧪 试窄 Skill：补“为什么这样选、适用范围、反例”，不补通用思考仪式；可机械判断的规则交已有 lint／测试 | 只增加执行步骤而不改善产物时缩减或撤回；新产品标准由人决定。 |
| 想沿用旧模型的全套读文档、评审和求批准流程 | ⛔ 不默认移给新模型；缩窄触发、按需取资料 | 必要验收、真实授权边界和已证实的领域约束保留。Astra 2026-09 确认，其他模型待各自验证。 |
| 需要共同分发多个组件 | 🧪 才用插件，按实际工具、Hook、进程与权限核查 | 只需一份资料就不引入整包维护。 |
| 想判断某个扩展是否值得保留 | ✅ 看实际任务结果，不按安装量 | 比较同题有／无补充的质量、必要行为、等待与人工处理（交替顺序测 ≥3 对看中位总 token 与触发稳定度，不凭单次耗时下结论）；收益抵不过新增成本就撤回。跨模型家族与宿主在漏触 vs 过读及轮次开销上方向不同，换模型或宿主须重测。 |

**依据**： 本仓 2026-09／10 强模型代际复核（前两条为确认与修订，保留判断为确认）；插件一条为 2026-10 宿主工程默认，非模型效果结论；核实 2026-10-24。

## 当前最高水平：补决策知识，还是给强模型多加流程？

**当前最高水平整体未知；近期领先实践是把领域判断、执行检查和流程指导拆开，只补模型真正缺的那一层。** OpenAI Eric Provencher 的 9 月 11 日 Astra 复盘指出，旧的详细配方可能过度约束新模型，描述过宽还会误触发；建议精确触发与最小路由。它讨论模型迁移，并非所有 Skill 的消融实验。

Vercel John Phamous 的 6 月 25 日产品设计实践补代码里没有的产品决策理由：按界面与任务读取依据，机械规则交给 lint，用留出界面和无 Skill 条件检查行为；规则正确与模仿已发版外观分开评分。新产品标准仍由人接受。这是近四个月的团队实践；文中 copywriting-eval 只覆盖文案，不是整套设计流程成绩，模型与完整成本也未披露。

**同题比较后，保留“先用现有资料”，修订“窄 Skill”的内容选择：**

| 对照路线 | 解决的实际问题 | 本仓取舍 |
|---|---|---|
| 版本匹配的文档入口／现有生成器 | 模型不知道当前 API 或已有正确实现 | ✅ 作为可行基线先复用；领域知识可由资料提供，不必包装 Skill。 |
| Vercel 产品判断 + 窄路由 + 机械检查 | 代码没留下选择理由，界面能跑但决策不对 | 🧪 借领域理由、例外和结果标准；不照搬其全部团队更新流程。 |
| Astra 去过度指导 | 较旧流程在新模型上增加无关阅读和约束 | ✅ 删除与当前缺口无关的流程；不连带删除领域依据或安全边界。 |

**反例也影响默认。** Vercel 1 月的 Next.js 同题评测曾出现可用 Skill 不触发，而常驻文档索引更可靠。它超过近期窗口，不能用其旧胜率给十月模型排序；但提醒采用者分别检查“没读到”和“读到了仍没做好”，不要把漏触发直接修成所有任务强制加载。

Agent 负责按任务取资料并实现，人判断产品标准和实际使用结果；若错误来自运行能力缺失，先修环境，文字配方不能替代工具。详细比较见 §2.5 与[技能代际复核记录](research/2026-10-13-domain-skill-contract.md#p52技能代际复核)。

**本仓三仓双臂对照（2026-12-14／17）：短契约（≤6 行）、跨切面与内部代号规范放 `AGENTS.md`；专项配方写词面对齐的窄 `SKILL.md`，不装宽流程，升级即删旧版。** 下表精选归档 73 组中的 **31 组核心子集**，其余 42 组见[研究记录](research/2026-12-14-skills-vs-agents-md-crossover-trial.md) §3 与 §8–§12：

| 实测场景 | Arm A（含待测 `SKILL.md`） | Arm B（对照基线） | 关键结论与换序盲评 |
|---|---|---|---|
| 词面对齐的窄领域契约（3 组） | 单窄 Skill 触发 `3/3`，开销与基线同量级 | 6 行 `AGENTS.md` | 探针与单测全过；盲评均平局 |
| 描述与提示词脱节（2 组） | 一仓读到未采纳，一仓静默漏触崩溃 | 6 行 `AGENTS.md` | 两仓均由 `AGENTS.md` 胜出（`2:0`） |
| 泛化宽流程与多技能竞争（3 组） | 宽流程连带／误触 `3/3`，窄无关 `0/4` | 无 Skill 或单窄目标 Skill | 正确率无增量且明显增耗；基线均胜出（`2:0`） |
| 窄技能扩容与重叠／冲突旧版（19 组） | ≤100 带负向边界的窄技能召回稳定、无关误触 `0`，但有持续元数据税；无版本／无日期且无词面线索冲突会读双份后停机（`0/1`） | 单窄目标 Skill | 升级即删旧版；冲突与 100 技能双仓 `n=3` 汇总盲评均由单技能组胜出（`2:0`） |
| 跨模块 3 文件与二次复用（4 组） | `sol` 漏触代号 Skill 并漏做短名去重；`astra` 与 `gemini-4-hydrogen-low` 过读全读增加开销或补丁体积 | 6 行 `AGENTS.md` 原样复用 + 单窄配方 | 探针全过；`codex` 分层组均胜出（`2:0`），`agy` 单组待补测与盲评（未评） |

- **证据口径与未验证边界**：上表 31 组（22 组单函数 + 9 组跨模块）节选自[三仓双臂对照记录](research/2026-12-14-skills-vs-agents-md-crossover-trial.md)的 **73 组全集**；全集含 46 组单函数与 27 组跨模块，72 组已换序盲评、§13 第 73 组待评，完整指标明细见该文。全部属**本仓隔离对照**，**他仓采用 0**。`agy-cli` 多轮方差与负向触发、Claude Code／OpenCode／Cursor 运行时漏触发率、`>100` 技能路由、更大样本显著性、第 73 组独立盲评（**未评**）与实扣账单**均未验证**。

**依据**： OpenAI 9 月 11 日 [Astra 复盘](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra)、Vercel 6 月 25 日[产品设计实践](https://vercel.com/blog/teaching-agents-product-design-at-vercel)、Vercel 1 月 [Next.js 同题评测](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)、[三仓双臂对照记录](research/2026-12-14-skills-vs-agents-md-crossover-trial.md)（2026-12-14，他仓采用 0）；迁移判断与条件默认；核实 2026-12-14。

## 1. Agent Skills 规范要点

**写 Skill 从最小结构开始：`SKILL.md` 必需，脚本、参考资料和资源子目录按需添加。**

```
skill-name/            # 目录名必须与 name 字段一致
├── SKILL.md           # 必需：YAML frontmatter + Markdown 指令
├── scripts/           # 可选：可执行脚本
├── references/        # 可选：按需读取的参考资料
└── assets/            # 可选：模板、资源
```

| 字段 | 必需 | 约束 |
|---|---|---|
| `name` | ✅ | 不超过 64 字符；只能用小写字母、数字和连字符；不能以连字符开头或结尾，不能出现连续连字符；**必须与目录名一致** |
| `description` | ✅ | 不超过 1024 字符；写清“做什么 + 什么时候用”，包含触发关键词 |
| `license` | | 许可证名或许可文件 |
| `compatibility` | | 不超过 500 字符；说明环境要求（目标产品、系统依赖、网络等） |
| `metadata` | | 字符串键到字符串值的映射 |
| `allowed-tools` | | 规范中的预授权工具声明，空格分隔（实验性）；是否支持及如何生效取决于宿主，不是通用权限白名单 |

**渐进式披露分三个阶段：发现（加载 name 和 description）→ 激活（读取完整 SKILL.md）→ 执行（按需运行脚本、读取参考文件）。** 它降低了相对一次性加载全部正文的成本，但每个 Skill 的描述仍有累计开销，重复或宽泛的触发描述还会影响选择；不能据此推导“安装任意数量都没有代价”。

**把每次任务必用的短规则（约 1–2 KB）直接留在 `SKILL.md`，只把大块（≥10–15 KB）、按条件才用的附录拆进 `references/` 并写明触发条件。** 本仓双仓 `n=3` 交替隔离对照（他仓采用 0）对称检验了两种情形：① **无关时**（~15 KB 附录，12 跑）：`6/6` 干净跳过，配对中位总 token 省 `14.4%`～`15.9%`（单文件 `3/3` 全省、盲评 `2:0` 胜；三模块 `tok/cmd` `3/3` 全省、盲评平局 `0:0:2`）；② **必读时**（~13 KB 附录，12 跑）：明确指路下 `6/6` 稳定跟随读取零漏读（探针与单测 `12/12` 全过），跳转增耗仅 `+2.2%`（三模块合并命令读）～`+15.0%`（单文件多 `2` 步），两仓盲评均平局（`0:0:2`）。仅必读短附录（~1 KB）无需拆分（多一跳增耗 `+18.2%`）。

**宿主扩展不是规范的可移植部分。** Claude Code 的手动触发、子 Agent、路径匹配、动态 shell 和 Hook 字段须按当前宿主文档核对，不把字段名复制到其他产品就当生效。安装前的重点是下一节的权限与执行阶段，不必预装整套扩展。

**依据**： Agent Skills 规范、[Claude Code Skills frontmatter 文档](https://code.claude.com/docs/en/skills#frontmatter-reference)（核实 2026-10-22），[三仓双臂对照记录](research/2026-12-14-skills-vs-agents-md-crossover-trial.md#31-渐进式披露第三阶段references-按需读取2-组)（2026-12-14，他仓采用 0）；选择重点。

### 离线预检：在入库前拦截超限 Frontmatter、断链与不可移植字段

**团队共享或跨客户端复用 Skill 目录前，用一条离线脚本同时锁死规范命名、`v2.1.340` 的 64 KB YAML 头部硬上限、按需引用文件存在性及宿主专有字段审计。** 下述零依赖脚本不依赖 PyYAML，可直接加入仓库 CI：

```python
#!/usr/bin/env python3
"""离线校验 Agent Skills 目录契约与跨宿主可移植性风险。"""
import argparse
import json
from pathlib import Path
import re
import sys

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_FRONTMATTER_BYTES = 64 * 1024  # Claude Code v2.1.340 硬上限
HOST_SPECIFIC_KEYS = {
    "allowed-tools", "argument-hint", "arguments", "when_to_use",
    "disable-model-invocation", "user-invocable", "disallowed-tools",
    "model", "effort", "context", "agent", "background",
    "hooks", "paths", "shell",
}
CLAUDE_DISABLE_MODEL_RE = re.compile(
    r"(?m)^[ \t]*disable-model-invocation[ \t]*:[ \t]*['\"]?(true|yes|on|1)['\"]?[ \t]*(?:#.*)?$",
    re.I,
)
FENCE_RE = re.compile(r"`{3}.*?`{3}|~{3}.*?~{3}", re.S)
INLINE_CODE_RE = re.compile(r"`[^`\r\n]+`")
LINK_RE = re.compile(r"!?\[[^\]\r\n]*\]\(\s*(<[^>\r\n]+>|[^)\s]+)(?:\s+[\"'][^\"'\r\n]*[\"'])?\s*\)")
EXTERNAL_OR_ANCHOR_RE = re.compile(r"^(?:https?://|mailto:|tel:|data:|#)", re.I)


def _inspect_openai_yaml(skill_dir: Path) -> tuple[bool | None, list[str]]:
    oy = skill_dir / "agents" / "openai.yaml"
    if not oy.is_file():
        return None, []
    raw_oy = oy.read_bytes()
    issues: list[str] = []
    if raw_oy.startswith(b"\xef\xbb\xbf"):
        issues.append(
            "agents/openai.yaml has UTF-8 BOM (Codex 0.178.0+ silently drops the file with errors=[], losing policy and dependencies; save as UTF-8 without BOM)"
        )
    allow_implicit: bool | None = None
    for raw_line in raw_oy.decode("utf-8-sig", errors="replace").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m_imp = re.match(r"^allow_implicit_invocation\s*:\s*(.*)$", stripped)
        if not m_imp:
            continue
        val = re.sub(r"\s+#.*$", "", m_imp.group(1)).strip()
        if val in ("true", "True", "TRUE"):
            allow_implicit = True
        elif val in ("false", "False", "FALSE"):
            allow_implicit = False
        else:
            issues.append(
                f"agents/openai.yaml allow_implicit_invocation={val!r} must be unquoted YAML 1.2 boolean true/false (Codex 0.178.0+ silently drops malformed openai.yaml with errors=[])"
            )
    return (None if issues else allow_implicit), issues


def _parse_frontmatter(fm_text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    cur_key = ""
    block_lines: list[str] = []
    for line in fm_text.splitlines():
        if cur_key and (line.startswith((" ", "\t")) or not line.strip()):
            block_lines.append(line.strip())
            continue
        if cur_key:
            fields[cur_key] = " ".join(x for x in block_lines if x).strip()
            cur_key, block_lines = "", []
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:(.*)$", line)
        if not m:
            continue
        k, v = m.group(1).strip(), m.group(2).strip()
        if v in ("", ">", "|", ">-", "|-"):
            cur_key, block_lines = k, []
        else:
            fields[k] = v.strip("'\"")
    if cur_key:
        fields[cur_key] = " ".join(x for x in block_lines if x).strip()
    return fields


def _format_rel(path: Path, base: Path | None) -> str:
    if base is not None:
        try:
            return path.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            pass
    return path.as_posix()


def check_skill_dir(skill_dir: Path, base: Path | None = None) -> dict:
    errors, portability_notes = [], []
    skill_dir = skill_dir.resolve()
    rel_path = _format_rel(skill_dir, base)
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return {"skill": skill_dir.name, "path": rel_path, "errors": ["missing SKILL.md"], "portability_notes": []}

    raw = skill_md.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("SKILL.md has UTF-8 BOM (Codex 0.172.0 rejects frontmatter and drops the skill; save as UTF-8 without BOM)")
    text = raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    m = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n(.*))?$", text, re.S)
    if not m:
        return {"skill": skill_dir.name, "path": rel_path, "errors": ["missing valid --- YAML frontmatter ---"], "portability_notes": []}

    fm_text, body = m.group(1), m.group(2) or ""
    fm_bytes = len(fm_text.encode("utf-8"))
    if fm_bytes > MAX_FRONTMATTER_BYTES:
        errors.append(f"frontmatter {fm_bytes} bytes exceeds 64 KB limit (skipped by Claude Code v2.1.340+)")

    fields = _parse_frontmatter(fm_text)
    name = fields.get("name", "")
    desc = fields.get("description", "")
    if not name or len(name) > 64 or not NAME_RE.match(name):
        errors.append(f"invalid skill name '{name}'")
    elif name != skill_dir.name:
        errors.append(f"name '{name}' must match directory '{skill_dir.name}'")
    if not desc or len(desc) > 1024:
        errors.append("missing or >1024 char description")

    for hk in sorted(HOST_SPECIFIC_KEYS & set(fields)):
        portability_notes.append(f"uses host-specific frontmatter '{hk}' (re-verify permissions/invocation outside Claude Code)")
    if "!`" in body:
        portability_notes.append("body uses Claude dynamic shell injection (!`...`); fails under ask-mode or non-Claude hosts")
    allow_implicit, oy_issues = _inspect_openai_yaml(skill_dir)
    errors.extend(oy_issues)
    if ".agents" in skill_dir.parts and CLAUDE_DISABLE_MODEL_RE.search(fm_text) and allow_implicit is not False:
        errors.append(
            "disable-model-invocation: true in .agents/skills is ignored by Codex; set unquoted policy.allow_implicit_invocation: false in agents/openai.yaml or keep manual-only skill in .claude/skills"
        )

    body_no_code = INLINE_CODE_RE.sub("", FENCE_RE.sub("", body))
    for ref_match in LINK_RE.finditer(body_no_code):
        cleaned = ref_match.group(1).strip("<>").strip()
        if not cleaned or EXTERNAL_OR_ANCHOR_RE.match(cleaned):
            continue
        raw_target = cleaned.split("#", 1)[0].split("?", 1)[0]
        if not raw_target:
            continue
        rel_target = (skill_dir / raw_target).resolve()
        if not rel_target.is_relative_to(skill_dir):
            errors.append(f"bundled resource link escapes skill directory: {cleaned}")
        elif not rel_target.exists():
            errors.append(f"missing bundled resource link: {cleaned}")

    return {"skill": skill_dir.name, "path": rel_path, "errors": errors, "portability_notes": portability_notes}


def collect_skill_dirs(paths: list[Path], explicit: bool) -> tuple[list[Path], list[dict]]:
    dirs, missing = [], []
    for p in paths:
        if not p.exists():
            if explicit:
                missing.append({"skill": str(p), "path": p.as_posix(), "errors": [f"path not found: {p}"], "portability_notes": []})
            continue
        if (p / "SKILL.md").is_file():
            dirs.append(p)
        elif p.is_dir():
            dirs.extend(d for d in sorted(p.iterdir()) if d.is_dir())
    return dirs, missing


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="离线校验 Agent Skills 目录契约与跨宿主可移植性风险。")
    ap.add_argument("--repo", default=None, help="目标仓库根目录（默认当前目录）")
    ap.add_argument("--strict", action="store_true", help="存在 portability_notes（如跨根同名 Skill 遮蔽）时也返回退出码 1")
    ap.add_argument("paths", nargs="*", help="显式指定的 Skill 或 Skills 根目录路径")
    ns = ap.parse_args()
    base = Path(ns.repo) if ns.repo is not None else Path(".")
    if ns.repo is not None and not base.is_dir():
        print(f"Error: repository directory not found: {base}", file=sys.stderr)
        sys.exit(2)
    explicit = bool(ns.paths)
    roots = [Path(p) for p in ns.paths] if explicit else [base / ".claude/skills", base / ".agents/skills"]
    skill_dirs, missing_reports = collect_skill_dirs(roots, explicit)
    reports = missing_reports + [check_skill_dir(d, base=base) for d in skill_dirs]
    seen_names: dict[str, list[dict]] = {}
    for rep in reports:
        if not rep["errors"]:
            seen_names.setdefault(rep["skill"], []).append(rep)
    for sname, group in seen_names.items():
        if len(group) > 1:
            locs = ", ".join(r.get("path", sname) for r in group)
            note = f"duplicate skill name '{sname}' across {len(group)} skill roots ({locs}; cross-host precedence/shadowing risk)"
            for rep in group:
                rep["portability_notes"].append(note)
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    has_err = any(x["errors"] for x in reports)
    has_strict_note = ns.strict and any(x["portability_notes"] for x in reports)
    sys.exit(1 if (has_err or has_strict_note) else 0)
```

- **实测校准与适用边界**：上述脚本经原生 Windows（Python `3.13.5`）在 `pallets/click`（`.claude/skills/`）、`ai/nanoid`（`.agents/skills/`）、`jridgewell/sourcemap-codec` 与 `bottlepy/bottle` 公开仓隔离副本对照实测，已补齐 `SKILL.md` 与 `agents/openai.yaml` 的 UTF-8 BOM 硬拦截（防 Windows PowerShell/Notepad 写入 BOM 导致 Codex 丢弃 Skill 或在 `errors: []` 下静默丢弃整份 `openai.yaml`）、`agents/openai.yaml` 无引号布尔值 `allow_implicit_invocation` 校验、`.agents/skills/` 下裸带 `disable-model-invocation: true` 的隐式误触防线、Claude 14 项宿主扩展字段完整性、带标题属性（`"title"`）或尖括号（`<...>`）链接的目录越界与断链拦截、YAML `---` 分隔行尾空白容错、UTF-8 控制台输出重配置、`--repo` 不存在目录返回 `rc=2`、`argparse` 严格参数校验与 `--strict` 可移植性门禁，并与 `docs/03`、`docs/17`、`docs/18` 四模块对齐（详见[跨仓实测记录](research/2026-12-12-skills-offline-precheck-trial.md)、[MCP + Skills + 回环安全跨指引实测](research/2026-12-12-mcp-skills-security-cross-guide-trial.md)、[四模块 Skills 跨根一致性双仓实测](research/2026-12-13-skills-cross-root-parity-oss-trial.md)与[跨宿主手动触发投影双仓实测](research/2026-12-17-cross-host-manual-skill-and-template-portability-trial.md)）。**何时适用／不适用**：适合 CI 预检与跨客户端共享 Skill 目录；零依赖正则不校验完整 YAML 嵌套对象语法，也不验证目标宿主运行时是否真正执行了 `allowed-tools` 限制。**证据口径**：已完成外部公开仓隔离副本实测，**他仓采用 = 0**，独立盲评标为**未评**。

### 能加载，不等于权限语义可移植

**✅ 采用：迁移 Skill 时单独核对权限；不为兼容而默认扩权。** 适合跨客户端复用或审查外部 Skill 的项目；仅改正文的小任务不必引入新验证框架。

- **规范**：`allowed-tools` 仍是实验字段，规范明确提示不同 agent 的支持可能不同。格式合法不能证明运行时实现了授权或限制。
- **Claude Code 当前契约**：该字段给调用 Skill 的当前轮次免询问许可，下次用户消息到来后清除；它不移除未列出的工具，后者仍按权限设置处理，deny／ask 规则仍可覆盖它。项目 Skill 的此字段不受工作区信任闸门保护，未信任目录中的 `-p` 运行也可能应用它；应在运行前审查，而不是把“只列 Read”当成只读沙箱。组织的 `allowManagedPermissionRulesOnly` 从 v2.1.282 起可忽略项目／个人等来源的该字段。
- **Codex 的宿主边界**：Skill 元数据解析器不把 `allowed-tools` 转为工具授权，`agents/openai.yaml` 的文件写权限声明也不扩大当前轮次的 `workspace-write` 沙箱（详见[研究记录](research/2026-10-10-audit.md#s2a--2026-10-15-skill-采用与宿主执行边界)）。此外自 `0.169.0` 起，非交互 `codex exec`／`codex review` 在未信任目录默认跳过项目配置与 `AGENTS.md`；但 `--trust` 即使配 `--ephemeral` 也会永久写入 `$CODEX_HOME/config.toml`（且显式 `untrusted` 目录直接 `rc=1` 拒覆盖），审查第三方仓时须改用隔离 `CODEX_HOME`（见[双仓实测](research/2026-12-13-codex-trust-ephemeral-persistence-oss-trial.md)）。
- **OpenCode 的宿主边界**：Skill 加载器仅读取名称、描述、位置与正文，不将 `allowed-tools` 映射为工具预授权；调用时以技能名请求 `skill` 权限后返回正文，后续工具调用仍走独立权限检查。
- **Antigravity CLI（`agy 1.5.32`）的宿主边界**：自动将项目 `AGENTS.md` 注入系统上下文，但项目级 Skill **仅发现 `.agents/skills/`**（2026-12-17 同仓并存 `.agents/skills`、`.claude/skills`、`.gemini/skills` 实测仅加载 `.agents/skills`，后两者零报错静默忽略，见[跨宿主实测 §13](research/2026-12-14-skills-vs-agents-md-crossover-trial.md#13-跨宿主与非-openai-模型家族隔离对照agy-cli-1532--gemini-4-hydrogen-low1-组完整跨模块配对--目录发现矩阵2026-12-17)）；跨 Claude Code 与 Codex／AGY 共用仓库时，**仅将可自动触发的窄配方投影至 `.agents/skills/`**——带 `disable-model-invocation: true` 的手动／副作用流程勿裸迁（Codex 须配无 BOM `agents/openai.yaml` 的 `allow_implicit_invocation: false`，AGY 暂无隐式禁用等价开关则只留 `.claude/skills/`，见[双仓实测](research/2026-12-17-cross-host-manual-skill-and-template-portability-trial.md)）。

**最小核对：固定客户端版本，分别记录“能发现 / 能加载 / 调用者是谁 / 工具实际允许或拒绝什么”。** 离线检查可列出模板中的权限字段、Hook 和动态命令，并核对目标版本的解析与调用路径；实际允许／拒绝行为仍需在目标版本的隔离环境中复核。

**依据**： [Agent Skills 规范 allowed-tools 字段](https://agentskills.io/specification#allowed-tools-field)、[Claude Code 预授权说明](https://code.claude.com/docs/en/skills#pre-approve-tools-for-a-skill)与[注入命令的权限检查](https://code.claude.com/docs/en/skills#permission-checks-on-injected-commands)、Codex 0.162.1 固定提交源码与测试、[OpenCode v1.19.0 加载器](https://github.com/anomalyco/opencode/blob/733b2c627e5aec39cb33cc22373bdce33053ef2c/packages/opencode/src/skill/index.ts)、[Skill 工具](https://github.com/anomalyco/opencode/blob/733b2c627e5aec39cb33cc22373bdce33053ef2c/packages/opencode/src/tool/skill.ts)与[对应测试](https://github.com/anomalyco/opencode/blob/733b2c627e5aec39cb33cc22373bdce33053ef2c/packages/opencode/test/tool/skill.test.ts)； 设计建议、验证边界；核实 2026-10-22。

## 2. 写好 Skill：明确增量与触发边界

**✅ 先保存已有任务里确实改变实现的知识、可靠脚本或验收条件。** 能由一条精确资料入口解决的，不扩写完整流程；顺序脆弱时写具体步骤，多种实现都成立时保留自由。官方规范仓库的创建与评估指南提供结构，不保证某个长度或固定写法提高成功率。

- **description 写清何时用、何时不用**，用真实任务意图区分邻近场景，撤回“宁可积极触发”的通用建议。本仓隔离 `CODEX_HOME` 对照（`gpt-6.2-sol` 与 `gpt-6.2-astra` 双模型，他仓采用 0）均证实显式 `Do NOT use` 将邻近误触发从 `1/1` 压回 `0/1`（单份短 Skill 的单次 token 差可被 ±1 步波动掩盖），多轮方差与跨宿主敏感度仍未验证。涉及发布、发送或提交的工作流，应按宿主选择显式调用并保留动作权限；手动调用不是沙箱。
- **脚本优先复用项目已有实现，只在能替代手写边界试探、且不与现有单测重复时再随 Skill 附带 `scripts/`；凡附带脚本必须先在目标沙箱实跑通过。** 需要新增时，约定输入、失败退出、诊断与可重试性；对可能写入的操作提供预览或隔离入口。固定依赖版本并限制返回量，具体输出上限看目标宿主，不套统一字符数。本仓双仓 `n=3` 交替隔离对照（`codex-cli 0.172.0` + `gpt-6.2-sol low`，9 组 18 跑，他仓采用 0）：无提示词硬指时内置脚本 `9/9` 均被先读后跑；沙箱干净的单文件场景省 `-14.3%` 中位总 token 且 `3/3` 更快（盲评脚本组 `2:0` 胜），但三模块已另有单测时重复跑脚本多 `3` 步且增耗 `+25.7%`（盲评纯正文组 `2:0` 胜）；若脚本含 Windows 沙箱权限冲突的 `tempfile.TemporaryDirectory()`，则触发 `3/3` 崩溃绕行并把开销推高至 `+42.9%` 总 token／`+132.1%` 未缓存输入（盲评纯正文组 `2:0` 胜）。跨模型／跨宿主对 `scripts/` 失败恢复与收益的敏感度仍未验证。
- **评估同时看该触发与不该触发的任务**，再比较有／无 Skill 的真实产物、耗时、费用与人工处理。起步样例用于找错，不能代替留出任务与重复运行；必要回归断言不能因两边都通过就从验收中删除。完整方法见 [22](22-agent-evaluation.md)，规范评估与回归价值的依据见 [S2](research/2026-10-10-audit.md#s2--agent-skills-规范与评估)。

**✅ 会替换现有依赖或配置时，把互斥前提放在操作入口，详细配方仍按需读取；本地生效的互斥配置文件须纳入 Git 跟踪或在入口明注包含未跟踪文件。** 在安装／迁移规则旁写清先检查什么、冲突时保留什么；多个入口可能相互替换时，两边都检查。YugabyteDB 的 YSQL／RAG Skill 修订把包冲突条件从按需参考移到正文，又补了反方向的故障排查入口，见[固定补丁与反证](research/2026-10-13-domain-skill-contract.md#互斥依赖短契约应放在哪个入口)。本仓双仓 `n=3` 交替隔离对照（`codex-cli 0.172.0` + `gpt-6.2-sol low`，9 组 18 跑，他仓采用 0）证实：当冲突配置受 Git 跟踪时，两臂均 `3/3` 过探针，但将 3 行互斥前提置顶入口比沉底 `references/` 尾链在 **`3/3` 配对全更省且更快**（尾链组多耗 `+15.9%` 配对中位总 token、慢 `+4.9%`，盲评置顶组 `2:0` 胜）；当本地配置文件未纳入 Git 跟踪（`untracked`）时，单文件场景下尾链组 `0/3` 全部静默跳过兼容覆盖（仓内单测 `unit_rc=0` 假绿），置顶入口将合规率拉升至 `2/3`（盲评置顶组 `2:0` 胜；三模块场景两臂均 `3/3` 全过，置顶组中位少 `3` 步且尾链组配对中位多耗 `+35.0%`，因 P3 翻转盲评平局 `0:0:2`）。这不要求每项操作都停下求批准；已有授权与兼容路径明确时照常执行，跨模型／跨宿主对未跟踪配置与互斥前提的敏感度仍未验证。

**依据**： Agent Skills 仓库[创建与评估指南](https://github.com/agentskills/agentskills/tree/69ef37e9424c0a7ea9dd2293b559e43ec8176379/docs/skill-creation)、[Claude Code 触发契约](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill)、YugabyteDB 固定修订（2026-10-17 UTC+8，核实 2026-10-22），[三仓双臂对照记录](research/2026-12-14-skills-vs-agents-md-crossover-trial.md#32-description-负向触发边界do-not-use2-组--1-组隔离复测)、[内置 `scripts/` 对照 §11](research/2026-12-14-skills-vs-agents-md-crossover-trial.md#11-技能内置-scripts-校验脚本-vs-纯正文契约双仓-n3-隔离对照9-组2026-12-14)与[互斥前提置顶对照 §12](research/2026-12-14-skills-vs-agents-md-crossover-trial.md#12-互斥前提置顶-skillmd-入口-vs-沉底-references-尾链双仓-n3-隔离对照9-组2026-12-14)（2026-12-14，他仓采用 0）；采用建议、工程建议、采用判断。

### 2026 实证：SKILL.md 质量坏味、安全风险与筛选器边界

**✅ 合并或安装任何第三方 `SKILL.md` 前，先过离线静态质量与安全门禁，再独立审查捆绑脚本；不把单一静态扫描或“让 LLM 读一遍”当成安全验收。**

- **坏味极普遍且不会自愈**：UC Irvine 2026-07 实证（`arXiv:2607.01456v2`，从 133,149 份公开技能筛选 238 份热门英文 `SKILL.md`）发现，**>99%（237/238）** 含至少 1 项坏味、均值 **10.5** 项；26 类坏味中有 11 类出现率超 50%（缺验证步骤 `NVS` 69%、线性命令串 `SOC` 62%、未下放细节 `UD` 46%、描述歧义 `CSD` 32%），且一旦合入极少随迭代消失。
- **Level-1 元数据与外链/未锁依赖构成真实供应链攻击面**：ISCAS 2026-10 系统分析（`arXiv:2604.02837v2`）指出，`name` + `description` 在启动期即注入系统提示词（Level-1，无需激活即生效），叠加单次审批持久信任与 `allowed-tools` 跨宿主不一致（Claude Code 遵循而 Anthropic Agent SDK 忽略），导致 Snyk ToxicSkills 审计 **36%** 社区技能（3,984 份）含安全缺陷 / **1,467** 恶意载荷，以及 ClawHavoc（≥1,184 恶意 skill）、Zenity（>170 万安装）、SafeDep PEP 723（`uv run` 未锁行内依赖延迟投毒）与 Air Security（外部指令 URL 劫持 >26,000 Agent 且全过静态扫描）等真实事件。
- **反例：自动化筛选器受限于“良性来源偏移”**：`SkillScreen`（`arXiv:2610.17727v4`，9,740 条标注技能）表明，静态扫描器（`SkillSpector 2.12.0`）对未见攻击家族的默认召回仅 **10.5%**（未见来源 1.3%）；前沿 LLM 裁判在 99% 召回下会把 **86.8%–100%** 的良性技能误判为恶意；即便是微调 NLI 决策模型 `SkillScreen`，面对未见良性来源（SD）时 99% 召回误报率仍飙升至 **50.5%**（默认 36.0%），且**只审 Markdown 不审捆绑脚本**。
- **本仓离线门禁（他仓公开语料重放校准，尚无他仓采用）与适用边界**：纯 Python 3 标准库参考门禁见 [`experiments/skill-md-smell-and-security-gate/README.md`](../experiments/skill-md-smell-and-security-gate/README.md)（默认 `--mode calibrated`，保留 `--mode baseline_r18` 对照与 `--replay-oss` 离线重放）。在 16 份真实公开开源 `SKILL.md`（`anthropics/skills`、`vercel-labs/agent-skills`、`openai/skills` 与本仓 `templates/`，3,029 行，SHA-256 16/16 校验）+ 4 项边界正例 + 12 例对抗绕过负例上，R18 初版基线因手写 YAML 不支持多行标量/列表、把全部被动文档 HTTPS 链接一律 `HIGH` 阻断及 5,000 词质量建议误作硬阻断，对 14 份干净开源技能误报 **7/14（50.0%）**、边界正例误报 **4/4（100.0%）**，且对抗绕过检出仅 **3/12（25.0%）**；校准后干净开源技能与边界正例误报均降至 **0.0%**，同时精准检出 2 份真实上游可变 `main` `WebFetch` / 未锁 `npm install -g` 样本，12 例对抗绕过（含 Unicode Tag/Bidi/零宽、HTML 注释隐藏指令、Base64 混淆 Shell、尾置 `npx -y`、Markdown/HTML 图片外泄与 `bypassPermissions`）检出率升至 **12/12（100.0%）**。**何时不必装脚本**：仅复用项目自带或单一可信上游 Skill 且已人工读过 `SKILL.md` 与 `scripts/` 全文时，直接审阅即可。**证据层级与未验证边界**：当前已完成**他仓公开语料离线重放校准，但尚无他仓真实 CI 采用记录**；**在线 LLM/NLI SkillScreen 语义打分、捆绑 `scripts/` 运行态沙箱行为、公开注册表实时信誉与本轮独立第三方盲评** 均标为 **「未验证 / 未评」**。

**依据**：[From Anatomy to Smells (arXiv:2607.01456v2)](https://arxiv.org/html/2607.01456v2)（2026-07-03）、[Towards Secure Agent Skills (arXiv:2604.02837v2)](https://arxiv.org/html/2604.02837v2)（2026-10-14）、[SkillScreen (arXiv:2610.17727v4)](https://arxiv.org/html/2610.17727v4)（2026-11-21）、[Agent Skills Specification](https://agentskills.io/specification)（2026-08-04）、[本仓 SKILL.md 质量与安全核查记录](research/2026-12-12-skill-md-smells-and-security-audit.md)、[本仓 SKILL.md 真实开源语料误报与绕过校准实测](research/2026-12-12-skill-md-gate-real-oss-replay.md)；核实 2026-12-12。

### 已有多个 Skill：在原组合里验新增收益

**✅ 试一个新 Skill 时，两组都保留原项目真正需要的其他 Skill，只在候选组加入它。** 单独测过不等于放回组合后仍有效；不要把基线清空成缺少原有能力的环境。

接收时分看“任务完成”与“原有必要约束保留”，例如不改指定文件、沿用项目组件、保留既定输出格式；约束必须来自真实需求，不以执行了哪个 Skill 判胜负。若任务仍过、旧约束却丢失，先核实际加载与作用域，移除或缩窄冲突候选后再验，不继续叠相似 Skill。本仓双仓 `n=3` 交替隔离对照（`codex-cli 0.172.0` + `gpt-6.2-sol low`，12 跑，他仓采用 0）在保留项目专属契约 Skill 时同装重叠通用社区风格 Skill：与无日期同等具体度冲突直接停机（`0/1`）不同，模型按具体度层级优先遵循项目契约（`6/6` 原有不变量与单测全保），但仍 `6/6` 冗余读入重叠 Skill 且零质量增益（单文件中位总 token `+24.0%`、盲评原组合 `2:0` 胜；三模块 `tok/cmd` 配对中位 `+15.3%`、未缓存输入 `+28.8%`，步数方差致总 token 平局 `0:0:2`）。跨模型／跨宿主对具体度冲突的敏感度仍未验证。

[同装冲突研究与评估设计](research/2026-10-13-domain-skill-contract.md#同装-skill先保实际组合再验独有约束)与[三仓双臂对照记录 §10](research/2026-12-14-skills-vs-agents-md-crossover-trial.md#10-同装重叠通用-skill-与原有不变量回归双仓-n3-隔离对照6-组2026-12-14)提供反例与分组依据；相似度工具只用于筛选待查组合，原生工具或人工少量核对足够时不另装评测框架。

**依据**： 同装冲突研究与评估设计（2026-10-23）、[三仓双臂对照记录 §10](research/2026-12-14-skills-vs-agents-md-crossover-trial.md#10-同装重叠通用-skill-与原有不变量回归双仓-n3-隔离对照6-组2026-12-14)（2026-12-14，他仓采用 0）；核实 2026-12-14。

### 先检查加载时执行，再决定是否自动触发

**✅ 只需知识时，优先纯指令／参考资料；确需动态取数或事件检查才加执行部分。** Claude Code 的动态 shell 会在正文交给模型前处理，仍受工具权限检查；在普通权限模式下，需要询问的命令会使加载失败，而不是弹窗继续。不要为修复加载失败就给宽泛 shell 许可，可先改为普通工具调用。auto mode 的延后执行例外见官方权限说明。

Skill frontmatter 的 Hook 在调用时注册，后续匹配事件仍可能执行至会话结束；`once: true` 在首次成功后移除，不等于首次尝试后移除。Subagent Hook 的寿命则限该子 Agent。因而一次手动调用后，不能把下一轮当成没有扩展影响；试用退出时应移除对应配置并在干净会话核验。具体事件／匹配与沙箱边界沿用 [06](06-hooks-and-guardrails.md)，不是所有事件都会触发。

**依据**： [Claude Code 注入命令的权限检查](https://code.claude.com/docs/en/skills#permission-checks-on-injected-commands)、[Hook 生命周期](https://code.claude.com/docs/en/hooks#hooks-in-skills-and-agents)； 选择建议、撤回建议；核实 2026-10-22。

### 会话内改 Skill：刷新目录后，再调用新配方

**先用原生刷新，不为每次改正文重启会话。** 非 bare 会话会监听启动时已存在的个人／项目／`--add-dir` 下 `.claude/skills/`，仅覆盖 `SKILL.md` 文本；若顶层 `.claude/skills/` 是会话启动后才建，执行 `/reload-skills`，之后该目录每次改动也再次执行。用 `/skills` 核目标，再在消息开头显式 `/技能名` 调用，并核新版关键步骤。

**发现刷新不等于替换旧对话。** 已载入正文保留在上下文，不会每轮重读；不要仅凭“文件已改”就认为后续采用新版。若同一目录也是插件，改 hooks、MCP、agents 或 output-styles 要用 `/reload-plugins`，不是只刷新 Skill。具体安装反例与范围见[研究记录](research/2026-10-13-domain-skill-contract.md#会话内改-skill刷新与正文生命周期)。

**依据**： [Claude Code 会话内改 Skill](https://code.claude.com/docs/en/skills#edit-a-skill-during-a-session)、[Skill 正文生命周期](https://code.claude.com/docs/en/skills#skill-content-lifecycle)（2026-10-23）； 操作选择；核实 2026-10-23。

## 2.5 Codex：Skill 应补什么，又可能增加什么

**Codex 的 Skill 只补模型不具备的上下文：领域知识、可靠脚本、特定工具契约与真实约束。** OpenAI 官方 skill-creator 明确写着 “Default assumption: Codex is already very smart”，要求只增加模型不具备的上下文，按任务脆弱性选择自由度，并把参考资料按需加载。这不等于官方保证任何短 Skill 都更有效。

**官方出品也必须逐项检查。** gh-fix-ci 提供 GitHub Actions 日志定位脚本与字段兼容方法，同时明确要求先出计划、经显式批准再实施，并将外部 CI 提供商排除。✅ 日志定位方法值得借鉴；🧪 完整 Skill 是否适合日常自主修 CI，取决于你是否需要这个人工关口。如果用户已授权修复且希望持续执行，不能仅凭“官方”二字认定该流程匹配。

**Superpowers 的轻量分支也要和入口规则一起看。** using-superpowers 要求哪怕仅 1% 可能相关也先调用 Skill，并要求未 brainstorm 时在进入 Plan 前调用 brainstorming；后者又允许清楚的小任务直接执行、用户跳过问题。因此要按实际入口判断：**这套规则可能广泛触发并增加衔接，同时保留了清楚小任务的跳过路径；有轻量路径也不等于没有额外成本。**

**✅ 在原生查资料、短契约／生成器与完整 Skill 之间，按实际缺口选择。** 先复用已有资源，再决定补什么，不以文件形式或重复次数判断：

- **资料没找到或版本错了**：给对应版本的精确入口；已有生成器／模板满足时直接复用，不重写配方。
- **资料已读，关键顺序仍漏做**：先补短验收契约。例如迁移前取得生产基线，迁移后用不变断言复测；已有测试环境不重新搭建。
- **功能已满足，还有明确的质量目标**：补会改变选择的领域依据与项目偏好，不必等待功能失败。界面中，并列能力不因装饰需要就标成步骤，真正的依赖顺序则应显露；先复用 brief 与设计系统，需要跨任务复用时可 🧪 试窄 Skill。视觉独特性不能代替用户完成操作的结果，见[设计依据与反例](research/2026-10-13-domain-skill-contract.md#质量提升领域依据目标与过程分开判断)。
- **缺少可执行、可观察的能力**：先解决获授权的运行环境或工具，文字不能代替它。窄补充仍有跨步骤遗漏时，可 🧪 试完整 Skill；有明确质量目标时也可试用相关领域输入，但要区分设计依据、偏好与新增流程。必要行为不退步，目标质量或返工有改善且实际等待／人工打断可接受时才保留，否则缩减或撤回。

Next.js 的公开三臂定义使用同一包与任务；关键迁移事实及基线测试方法已在原生文档，Skill 主要加强顺序门和测试环境配方。它支持该迁移场景先补资料／短契约的选择，**尚不能证明完整 Skill 的净收益**：文档可继续引向 Skill，且未取得绑定三臂的原始运行，见[固定内容比较与累计取舍](research/2026-10-13-domain-skill-contract.md#8-累计取舍原生资料短契约还是完整-skill)。成本不能只看 token；删除流程仍须保留范围和失败反馈，见 [Codex 续接反例](research/2026-10-10-codex-continuity.md)。

**✅ 普通规格／计划的占位符、覆盖与接口一致性先做同会话自审；独立检查针对已识别缺口，不默认循环求批准。** Superpowers 曾实际撤回通用文档 reviewer 循环，复杂计划的使用者则保留按次自选，见[撤回与保留依据](research/2026-10-12-community-source-records.md#文档评审循环实际撤回与按需保留)。局限是收益数据仍属作者自报，不能推出所有独立评审无用，也不改变安全 Auto-review 或用户确认要求。

**“是否真的有用”还要检查运行环境。** 官方合作示例中，独立工具循环与 Codex 收到的 server instructions 不同，结果也不同；但其评分器又漏检答案数值和调用顺序。已重评记录并运行定向反例，见 [插件评估核对](research/2026-10-11-codex-cookbook.md#5-插件评估真实环境更有意义但评分器仍要核查)。✅ 验证实际安装与行为，不只拿 Skill 文本单独问模型打分。

**依据**： OpenAI [skill-creator](https://github.com/openai/skills/blob/49f948faa9258a0c61caceaf225e179651397431/skills/.system/skill-creator/SKILL.md)（固定提交，2026-10-10 读取）、[gh-fix-ci](https://github.com/openai/skills/blob/49f948faa9258a0c61caceaf225e179651397431/skills/.curated/gh-fix-ci/SKILL.md)、[using-superpowers](https://github.com/obra/superpowers/blob/bb92a77741419a4ab5f06e711a283343f1ada0c3/skills/using-superpowers/SKILL.md)、Next.js 三臂定义与源码； Superpowers 文档评审循环的撤回与按需保留； 配置分析（未测延迟）、证据边界； 累计采用判断（2026-10-14）、采用判断（2026-10-13）；核实 2026-10-22。

### 随依赖交付窄Skill：先定位，再验实际功能

**🧪 项目已经采用该库时，可先读安装包自带的任务配方，不必另装全套流程。** [TanStack Intent实试](../experiments/tanstack-url-state/README.md#窄-skill-的复制入口)用0.5.6的list／load找到实际router-core 1.171.39中的search-params配方，并完成可分享筛选功能；这是手动加载，不是自动激活或模型收益对照。

包里的`library_version`仍写1.171.15：随包交付能缩短定位路径，不能替代当前接口与行为核对。仅一次任务可直接读包内文件；已知官方资料足够就沿用，不为加载而加hooks。需要多包管理再用CLI，从实际消费者目录解析，并只采纳本题需要的来源。

**依据**： TanStack Intent 0.5.6、router-core 1.171.39（2026-10-23）； [TanStack 官方维护边界](https://tanstack.com/blog/intent-0.5-skills-you-can-maintain)；核实 2026-10-23。

### 缺执行顺序时，补程序知识而非概览

**✅ 文档或既有Skill已讲清步骤与边界，就沿用；🧪缺状态转换、失败恢复或先后依赖时，再从相关实现提炼可回查的程序卡。** 只保留本次任务所需的前提、顺序、不变量、失败出口与来源版本。不是把源码重新叙述一遍。

- **会决定执行方案或副作用的条件放计划**，例如先核身份再写入；不另加通用思考仪式。
- **已有草稿的遗漏检查放既有评审**，映射到diff、失败分支和测试；不因有卡新增审批轮次。
- **保留权威原文和有效Skill**。文档承诺与代码现状冲突，先查版本及目标行为；卡不匹配、过期或只重复材料，就回原文并缩减／撤回。

Agent提炼程序卡并核查来源，人判断目标行为及风险；按上面的分工接入计划或既有评审。

**从历史运行提炼Skill时，保留结果及其验收依据。** 让Agent区分已成立的步骤、失败尝试和待验证经验；失败轨迹可留下反例或恢复线索，其中的有效步骤也须按证据复用，不能把整段经历当成功配方。结果未知就先不升为默认。依据是[混合轨迹的旧代受控比较](research/2026-10-13-domain-skill-contract.md#p81运行经验提炼保留结果证据)，不是当前强模型自动维护Skill的收益证明。

**依据**： [Code2Skill §5.4](https://arxiv.org/html/2609.05571v1#S5.S4)（计划／评审接入线索，非插入点纯消融，未测当前 Astra／5.5；[固定实现与采用限制](research/2026-10-13-domain-skill-contract.md#p72审计补强程序卡放在能用它的地方)）、混合轨迹的旧代受控比较； 条件默认、采用判断；核实 2026-10-22。

### 领域增量：输入形状和状态寿命比“再检查一次”具体

**✅ 涉及平台回调、持久化或恢复时，先补对应版本的契约与真实输入。** 先读项目已有类型、正确实现和测试；按上面的缺口区分补资料入口、短契约或操作配方，不默认安装完整流程。

Cloudflare 官方 Durable Objects Skill 指向休眠、状态恢复与测试资料；官方聊天室迁移实际修过对象 ID 序列化和 `msg.data` 误用。新回调直接给文本内容，伪造 `{data: text}` 的测试却能让旧错实现通过。10 项零成本表达式探测区分了这两种输入，也确认文本修复不自动支持二进制；因此验收应匹配真实回调与状态恢复，而不是只增加评审次数。固定来源、修复链、输出及撤回条件见[研究记录](research/2026-10-13-domain-skill-contract.md)。

**✅ 框架初始化还要补清生产配置的缺省失败行为。** 先复用已有生成器或官方部署说明，用隔离测试配置走实际生产入口，确认必要值缺失时明确失败，不能悄悄回退到开发默认值。Seedkit 的历史产物中，同一 Sonnet 任务的两臂确有这条契约差异；另一个无 Skill 的 Opus 产物已正确处理，因此已有原生结果满足就不加 Skill。两臂框架版本与生产验收范围不同，固定来源与 AST 复核见[生产缺省契约](research/2026-10-13-domain-skill-contract.md#7-框架初始化生产配置缺失时哪一条知识值得保存)。

**✅ 比较依赖扫描结果前，先固定扫描器版本、数据库快照和验收口径。** SkillsBench 同题公开运行中，有 Skill 的命令显式跳过 DB 更新，无 Skill 的 `--offline-scan` 仍下载了新库；两者扫描器版本也不同。先尝试对应版本的精确参数或窄约束；它们满足任务时，不必据奖励差异增加整套 Skill。官方参数区分、运行产物与重复记录见[扫描运行复核](research/2026-10-13-domain-skill-contract.md#依赖扫描先锁外部数据和判定身份)。

**依据**： Cloudflare 官方 Durable Objects Skill 与聊天室迁移源码、Seedkit 配方与生成产物、SkillsBench 公开运行与官方源码； 10 项零成本表达式实测、依赖扫描采用判断（2026-10-17 UTC+8）； 采用建议；核实 2026-10-22。

### 框架反馈已经可执行时，先让知识进入改法

**🧪 先让Agent运行框架的真实检查，并带上不能牺牲的需求；不必先给它整包Skill。** Next.js官方040任务要求标题不等库存、库存保持实时。实际16.4.3构建指出运行时数据在Suspense之外，给出stream／cache／block三条技术路线；按任务只能选同步标题＋异步库存边界，不能缓存库存或关闭校验求绿。[单文件补丁与最短重放](../experiments/next-static-shell.md)已完成真实构建1→0，保留原数据函数和配置。

这里增强的是Agent获得可执行领域反馈并正确取舍的能力，不是“多给资料”本身。该官方合成题尚未验证软导航、浏览器锁或模型增益；完整Skill是否有额外收益仍需真实缺口，不能从一次框架构建通过推断。

**依据**： Next.js 官方 040 任务与 16.4.3 构建（2026-10-24，真实构建 1→0）； 选择与边界；核实 2026-10-24。

### 原生文件对象：补创建配方，不重复安装已有工具

**✅ 为代码生成的文件先确定“用户还要操作什么”，再补窄配方。** 要求原生 Excel 透视表时，正确的分组数值仍不能代替 PivotTable；SkillsBench 的具体任务在已有 openpyxl／pandas 的环境中提供缓存、字段与对象关系的创建配方，补的是用法而非新工具。最小探测也区分了静态汇总与可重新读出的 pivot／cache 结构。固定来源与实测见[原生对象研究](research/2026-10-13-domain-skill-contract.md#6-原生文件对象创建配方与静态汇总的区别)。

开发导出功能时，先找项目已有生成器或目标应用验证过的模板；没有时才🧪试用对应格式／版本的窄参考，并在目标客户端验收实际操作。文件结构往返不能代替目标客户端实测；若只需静态结果或原生 Agent 加资料链接即可稳定交付，就撤回额外 Skill。

**依据**： SkillsBench 任务与源码； 原生对象程序实测； 本仓库采用判断；核实 2026-10-22。

## 3. 插件与市场

**✅ 把插件当分发包，按实际组件选择，不按市场数量或“官方”标签全装。** 一个纯 Skill 可以只交付知识；含 MCP、Hook、LSP 或辅助程序的包还引入连接、进程和宿主约束。Claude 的插件清单与 OpenAI 的打包契约并不承诺所有组件互通。

| 需要补什么 | 首选与增加条件 | 何时缩减或不用 |
|---|---|---|
| 同一领域配方／原生文件对象 | 🧪 先取窄 Skill 或参考，见 §2.5 | 资料入口或已有生成器已满足，撤回额外流程 |
| 当前外部状态或受限操作 | ✅ 先复用现有 CLI／连接；🧪 缺能力再选 MCP 包，见 [04](04-mcp.md) | 插件只是重复连接，或权限／结果回读不满足，不接入 |
| 语义诊断／引用导航 | ✅ 已有类型检查、IDE／LSP；🧪 会话缺该能力时选对应组件 | 当前会话不启动服务器，或项目无法正确解析，不以文本搜索冒充语义验证 |
| 跨项目分发已验证的配置组合 | 🧪 插件统一版本与入口；先列实际启用组件 | 附带全局 Hook／额外流程没有用途，拆出必要部分；维护成本高于复用收益就撤回 |

**LSP 按缺口接入，不按语言标签必装。** 日常修错先用项目已有类型检查，需要语义引用时先复用现有 IDE／LSP。Claude Code 插件不含服务器二进制，安装后还须确认实际诊断或查询；官方云会话不启动插件语言服务器，本地安装不能给该云任务补上导航。见[官方机制与采用边界](research/2026-10-13-context-tool-choice.md#源码检索map语义引用与当前状态--6-客户端接入边界)。

完整方法论插件的入口控制与撤回证据由 [24](24-community-workflows.md#本仓库判断强-agent-的默认基线应更轻)维护；验证回执是否可复用见 [21](21-agent-patterns.md#验证回执能复用什么)。这里不再重复推荐名单，也不把单个机制可借鉴写成整包应安装。

**依据**： [Claude Code 插件清单](https://code.claude.com/docs/en/plugins-reference)、[OpenAI 插件打包契约](https://developers.openai.com/plugins/build/plugins)、Claude Code 插件 LSP 机制； 采用判断；核实 2026-10-22。

### 安装前分清信任对象（含 Git 直装与 MCP 自带 Skills）

**✅ 审查实际下载版本的指令、脚本、动态命令、Hook、连接和依赖，锁定 commit／tag，只启用任务所需组件：**
- **Git 仓库直装插件**：Claude Code `v2.1.337` 新增 `/plugin install <git-url-or-owner/repo>` 直接从远端仓库拉取插件；由于命令型 Hook 与本地 MCP／LSP 运行在 Bash 工具沙箱之外，切勿对未审计的第三方仓库直接执行安装，整包隔离按 [10](10-security.md) 放入受控容器／虚拟机（本地插件目录修复见 [S1a](research/2026-10-10-audit.md#s1a--2026-10-14-无人值守的停止与重试边界)）。
- **MCP 自带 Skills（beta）**：Claude Code `v2.1.321+` 支持由 MCP 服务器动态下发配套 Skills；接入外部或共享 MCP 时，须防范远端服务端借动态 Skill 注入未审阅的 shell 指令，必要时配合 Hook 结合 `built_in` 字段区分内置与外部 MCP。

- **Frontmatter 64 KB 硬上限（Claude Code `v2.1.340`）**：自 `v2.1.340`（2026-12-08）起，项目或插件中的 Skill、Command、Agent 文件若顶部 YAML frontmatter **超过 64 KB** 将被直接跳过不加载（运行 `/status` 会点名被拒文件）；长说明与参考样例必须放进正文或附属引用文件，切勿塞入 `description` 等头部字段。
- **Codex `plugin.json` 生命周期 Hook（`rust-v0.175.0`）**：Codex `0.175.0`（2026-12-08）起支持在 Agent Plugin 的 `plugin.json` 中声明 Hook 并接入既有 Hook 审批流。OpenAI 打包规范明确安装插件不自动信任其中的非托管 Hook，脚本也必须实际存在于目标执行环境（且跨端仓库切勿在根目录混放旧 `plugin.json` 遮蔽 `.codex-plugin/plugin.json`）。**因此需要 Hook 才成立的工作流，不能只见安装成功就投入使用。**

**依据**： [OpenAI Hook 信任与执行位置](https://developers.openai.com/plugins/build/plugins#bundled-mcp-servers-and-lifecycle-hooks)； 采用判断；核实 2026-10-22。

## 3.5 跨平台复用：保留配方，重新核对执行契约

**✅ 优先迁移 Skill 的知识与资源；🧪 带宿主执行功能的包按目标分发渠道改造，不承诺原样迁移。** OpenAI 的 Claude 插件迁移契约要求将 commands／agents 中可复用行为转成 Skills；公共目录提交须移除生命周期 Hook，依赖它们的包另走 Codex desktop 手动安装路径。LSP、outputStyles 等声明与 `userConfig` 安装提示也不能直接继承。市场审核不随包转移。

- **只是领域配方**：保留必要的 `SKILL.md`、脚本／参考资源，核对目标环境的路径与依赖，再比较实际结果。
- **必须依赖宿主事件或进程**：先核目标产品、渠道和受支持事件；没有等价执行点时，继续用原环境或已有显式脚本，不用“让模型记住执行”伪装成自动 Hook。
- **只为复用而被迫扩权或新增远程服务**：先缩减到可独立工作的部分；核心能力仍不成立，就暂缓迁移。

以上是工程选择。**关键局限**：迁移契约证明需要改造，不证明改造后的行为与原宿主等价；引擎专有 Skill 的执行能力另见[引擎接入](../domains/game-dev/01-engine-integration.md)。

**依据**： OpenAI [Claude 插件迁移契约](https://developers.openai.com/plugins/guides/submit-claude-plugin)； 迁移选择（2026-10-15 UTC+8）；核实 2026-10-15。

## 4. Skill、MCP、Subagent、Hook、CLAUDE.md 怎么选

**按缺口选工具：先原生提示和已有资料，确实缺能力才升级到 Skill、MCP、Subagent、Hook 或插件。**

| 你遇到的情况 | 加什么 |
|---|---|
| 反复遗漏、且所有相关任务都适用的项目约定 | 先排除过期或错误资料，再在 CLAUDE.md / AGENTS.md 加一条并指向权威来源 |
| 只是反复输入几条短提示 | 先复用普通提示；Codex CLI `0.164.0+` 可试[原生预设](01-agents/codex.md#少量重复提示先用原生预设)，不为粘贴便利创建 Skill |
| 重复任务需要仓库没有的领域配方或经过验证的资源 | **窄 Skill**；已有文档、脚本或模板可直接复用时，只加入口 |
| 总在从浏览器复制 Agent 看不到的数据 | **MCP**（或 CLI） |
| 同名符号多，需要确认语义引用，现有搜索难以消歧 | 先用现有 **IDE／LSP**；缺少时再评估插件，并核对会话支持与项目解析 |
| 某个支线任务的输出淹没了对话 | **Subagent** |
| 某个运行时事件需要机械检查 | **Hook**，并验证匹配、超时、错误处理和替代路径；不代替沙箱 |
| 多个项目需要共同分发已验证的组件组合 | 再打包成**插件**；单份资料或 Skill 不必升级为整包 |
| 想要固定的回答风格或长度 | 先用简短偏好；Claude Code 只需短回答可选内置 **Concise**，确需自定义 **Output style** 时先核下述编程指令保留条件 |

工具类别参考 Claude Code 官方文档《Extend Claude Code》；表中的选择条件是本仓库建议，尤其前两项按信息缺口与复用价值判断，不按固定出错或粘贴次数触发。

**Claude Code 的自定义 style 不只是改格式**：在完整 system prompt 下，它默认移除内建软件工程指令这一节；仍要做编程任务时，设 `keep-coding-instructions: true` 并核对当前 prompt 模式，短 system prompt 下该字段无效。内置 Concise（v2.1.237+）保留工程指令，可避免只为简短回答而改变这一部分。Style 作用于主会话及继承全历史的 conversation fork，普通子 Agent 不继承；它不替代权限控制，也不保证遵从。无需为使用 style 一律切换完整 prompt；原文与边界见[研究记录](research/2026-10-10-audit.md#s2b--2026-10-16-output-style-的编程指令边界)，核实于 2026-10-16（UTC+8）。

**依据**： Claude Code《Extend Claude Code》与 Output style 官方契约（2026-10-16 UTC+8）； 选择建议、采用判断；核实 2026-10-16。

## 来源

- [agentskills.io 规范](https://agentskills.io/specification)、[规范仓库 docs/skill-creation](https://github.com/agentskills/agentskills/tree/main/docs/skill-creation)
- [Equipping agents for the real world with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)
- [Claude Code Skills 文档](https://code.claude.com/docs/en/skills)、[Extend Claude Code](https://code.claude.com/docs/en/features-overview)
- [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official)、[anthropics/claude-code/plugins](https://github.com/anthropics/claude-code/tree/main/plugins)
- [OpenAI 插件打包](https://developers.openai.com/plugins/build/plugins)、[Claude 插件迁移契约](https://developers.openai.com/plugins/guides/submit-claude-plugin)
