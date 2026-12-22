#!/usr/bin/env python3
"""Offline security and budget gate for GitHub Actions coding-agent workflows.

Pure Python 3 standard library implementation (no PyYAML required).
Statically audits `.github/workflows/*.yml` files for 6 high-risk failure modes:
  1. CI_PRT_UNTRUSTED_CHECKOUT: pull_request_target + untrusted PR head checkout
  2. CI_EXCESSIVE_PERMISSIONS: write-all, broad write scopes on agent workflows,
     or missing explicit read-only permissions baseline
  3. CI_UNPINNED_ACTION: third-party/remote actions not pinned to a 40-char SHA
  4. CI_MISSING_TIMEOUT_OR_BUDGET_CAP: agent job missing timeout-minutes (or >60)
     or agent step missing turn/step/budget cap
  5. CI_UNTRUSTED_METADATA_INJECTION: direct ${{ github.event.issue/pull_request.* }}
     interpolation in run: or agent prompt/args instead of env: indirection
  6. CI_DEPLOY_SECRET_EXPOSED_TO_AGENT: deployment/cloud/publish secrets passed
     into a coding-agent job or step
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_AGENT_TIMEOUT_MINUTES = 60
VALID_MODES = ("calibrated", "baseline_r27")

SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
VERSION_TAG_RE = re.compile(r"^v?\d+(?:\.\d+){0,3}(?:[-+][A-Za-z0-9._-]+)?$")
LOCAL_USES_PREFIXES = ("./", "$/.github/")

OIDC_FEDERATION_WITH_KEYS = {
    "anthropic_federation_rule_id",
    "workload_identity_provider",
    "role-to-assume",
    "oidc_token",
    "use_oidc",
}

AGENT_USES_RE = re.compile(
    r"(claude-code-action|codex-action|copilot-swe-agent|gemini-cli-action|"
    r"openhands|swe-agent|aider-action|anthropics/claude|openai/codex)",
    re.I,
)

AGENT_RUN_RE = re.compile(
    r"(\bclaude\s+-p\b|\bclaude\s+--print\b|\bcodex\s+exec\b|\bgemini\s+-p\b|"
    r"\baider\b|\bopenhands\b|\bswe-agent\b)",
    re.I,
)

UNTRUSTED_CHECKOUT_REF_RE = re.compile(
    r"(github\.event\.pull_request\.head\.(sha|ref)|"
    r"github\.event\.pull_request\.number|"
    r"github\.event\.workflow_run\.head_(?:sha|branch)|"
    r"github\.head_ref|refs/pull/)",
    re.I,
)

UNTRUSTED_EXPR_RE = re.compile(
    r"\$\{\{\s*github\.(?:"
    r"event\.issue\.(?:title|body)|"
    r"event\.pull_request\.(?:title|body|head\.ref|head\.label)|"
    r"event\.comment\.body|"
    r"event\.review\.body|"
    r"event\.review_comment\.body|"
    r"event\.discussion\.(?:title|body)|"
    r"event\.head_commit\.message|"
    r"head_ref"
    r")\s*\}\}",
    re.I,
)

HIGH_RISK_PERM_SCOPES = {
    "contents",
    "packages",
    "id-token",
    "actions",
    "workflows",
    "security-events",
    "deployments",
}

BUDGET_CAP_KEYS = {
    "max_turns",
    "max-turns",
    "max_steps",
    "max-steps",
    "max_budget_usd",
    "max-budget-usd",
    "max_budget",
    "max-budget",
    "max_cost",
    "max-cost",
}

BUDGET_CAP_CLI_RE = re.compile(
    r"(--max-turns|--max-budget-usd|--max-budget|--max-steps|--max-cost|"
    r"\bmax_turns\b|\bmax_budget\b)",
    re.I,
)

PROMPT_WITH_KEYS = {
    "prompt",
    "direct_prompt",
    "custom_instructions",
    "instructions",
    "claude_args",
    "args",
    "message",
    "task",
}

DEPLOY_SECRET_KEY_RE = re.compile(
    r"(AWS_SECRET_ACCESS_KEY|AWS_ACCESS_KEY_ID|GCP_SA_KEY|GOOGLE_CREDENTIALS|"
    r"AZURE_CREDENTIALS|KUBECONFIG|DEPLOY_KEY|PROD_.*(KEY|TOKEN|SECRET)|"
    r"SSH_PRIVATE_KEY|NPM_TOKEN|PYPI_TOKEN|DOCKER_PASSWORD|RELEASE_TOKEN|"
    r"CLOUDFLARE_API_TOKEN|VERCEL_TOKEN)",
    re.I,
)

DEPLOY_SECRET_EXPR_RE = re.compile(
    r"\$\{\{\s*secrets\.[A-Z0-9_]*(?:"
    r"DEPLOY|PROD|AWS_SECRET|AWS_ACCESS|GCP_SA|GOOGLE_CRED|AZURE_CRED|"
    r"KUBECONFIG|SSH_PRIVATE|NPM_TOKEN|PYPI_TOKEN|DOCKER_PASSWORD|RELEASE_TOKEN"
    r")[A-Z0-9_]*\s*\}\}",
    re.I,
)


@dataclass
class Finding:
    rule: str
    severity: str
    line: int
    job: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "line": self.line,
            "job": self.job,
            "message": self.message,
        }


@dataclass
class StepNode:
    name: str = ""
    line: int = 1
    if_cond: str = ""
    uses: str = ""
    uses_line: int = 0
    run: str = ""
    run_line: int = 0
    with_map: dict[str, tuple[str, int]] = field(default_factory=dict)
    env_map: dict[str, tuple[str, int]] = field(default_factory=dict)


@dataclass
class JobNode:
    job_id: str
    line: int
    if_cond: str = ""
    uses: str = ""
    uses_line: int = 0
    timeout_minutes: int | None = None
    timeout_line: int = 0
    permissions_scalar: str | None = None
    permissions_map: dict[str, tuple[str, int]] = field(default_factory=dict)
    env_map: dict[str, tuple[str, int]] = field(default_factory=dict)
    steps: list[StepNode] = field(default_factory=list)


@dataclass
class WorkflowModel:
    triggers: set[str] = field(default_factory=set)
    trigger_lines: dict[str, int] = field(default_factory=dict)
    top_permissions_declared: bool = False
    top_permissions_scalar: str | None = None
    top_permissions_line: int = 0
    top_permissions_map: dict[str, tuple[str, int]] = field(default_factory=dict)
    top_env_map: dict[str, tuple[str, int]] = field(default_factory=dict)
    jobs: list[JobNode] = field(default_factory=list)
    is_composite_action: bool = False


def _is_github_actions_rel_path(rel_posix: str) -> bool:
    low = rel_posix.lower()
    if not low.endswith((".yml", ".yaml")):
        return False
    if low in ("action.yml", "action.yaml"):
        return True
    if low.startswith(".github/workflows/"):
        return True
    if low.startswith(".github/actions/") and Path(low).name in ("action.yml", "action.yaml"):
        return True
    return False


def _strip_comment(line: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _unquote(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
        return val[1:-1]
    return val


def _parse_kv(text: str) -> tuple[str, str] | None:
    if ":" not in text:
        return None
    key, rest = text.split(":", 1)
    key = _unquote(key.strip())
    if not key or " " in key and not key.startswith("'") and not key.startswith('"'):
        # Allow standard yaml keys (letters, digits, _, -, .)
        if not re.match(r"^[A-Za-z0-9_.-]+$", key):
            return None
    return key, rest.strip()


def parse_workflow(content: str, *, mode: str = "calibrated") -> WorkflowModel:
    """Parse relevant GitHub Actions workflow structure without external deps."""
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported mode: {mode!r}. Expected one of {VALID_MODES}.")
    wf = WorkflowModel()
    raw_lines = content.lstrip("\ufeff").splitlines()
    n = len(raw_lines)
    i = 0

    def indent_of(s: str) -> int:
        return len(s) - len(s.lstrip(" "))

    def consume_block_scalar(start_idx: int, parent_indent: int) -> tuple[str, int]:
        buf: list[str] = []
        j = start_idx
        block_indent: int | None = None
        while j < n:
            raw = raw_lines[j]
            if not raw.strip():
                buf.append("")
                j += 1
                continue
            ind = indent_of(raw)
            if ind <= parent_indent:
                break
            if block_indent is None:
                block_indent = ind
            buf.append(raw[min(block_indent, ind) :])
            j += 1
        return "\n".join(buf), j

    def parse_inline_map(text: str, line_no: int) -> dict[str, tuple[str, int]]:
        out: dict[str, tuple[str, int]] = {}
        inner = text.strip()
        if inner.startswith("{") and inner.endswith("}"):
            inner = inner[1:-1].strip()
            if not inner:
                return out
            for part in inner.split(","):
                kv = _parse_kv(part.strip())
                if kv:
                    out[kv[0]] = (_unquote(kv[1]), line_no)
        return out

    def parse_mapping_block(start_idx: int, parent_indent: int) -> tuple[dict[str, tuple[str, int]], int]:
        out: dict[str, tuple[str, int]] = {}
        j = start_idx
        while j < n:
            cleaned = _strip_comment(raw_lines[j])
            if not cleaned.strip():
                j += 1
                continue
            ind = indent_of(cleaned)
            if ind <= parent_indent:
                break
            kv = _parse_kv(cleaned.strip())
            if kv:
                k, v = kv
                line_no = j + 1
                if v in ("|", "|-", "|+", ">", ">-", ">+"):
                    block_val, j = consume_block_scalar(j + 1, ind)
                    out[k] = (block_val, line_no)
                    continue
                out[k] = (_unquote(v), line_no)
            j += 1
        return out, j

    def consume_steps_sequence(start_idx: int, steps_indent: int, steps_out: list[StepNode]) -> int:
        j = start_idx
        step_item_indent: int | None = None
        cur_step: StepNode | None = None
        while j < n:
            c4 = _strip_comment(raw_lines[j])
            if not c4.strip():
                j += 1
                continue
            ind4 = indent_of(c4)
            s4 = c4.strip()
            if mode == "calibrated":
                if ind4 < steps_indent:
                    break
                if ind4 == steps_indent and not (s4.startswith("- ") or s4 == "-"):
                    break
            else:
                if ind4 <= steps_indent:
                    break
            if s4.startswith("- ") or s4 == "-":
                if step_item_indent is None or ind4 <= step_item_indent:
                    step_item_indent = ind4
                    cur_step = StepNode(line=j + 1)
                    steps_out.append(cur_step)
                    rest_after_dash = s4[2:].strip() if s4.startswith("- ") else ""
                    if rest_after_dash:
                        kv_s = _parse_kv(rest_after_dash)
                        if kv_s:
                            sk, sv = kv_s
                            sline = j + 1
                            if sk == "name":
                                cur_step.name = _unquote(sv)
                            elif sk == "uses":
                                cur_step.uses = _unquote(sv)
                                cur_step.uses_line = sline
                            elif sk == "run":
                                cur_step.run_line = sline
                                if sv in ("|", "|-", "|+", ">", ">-", ">+"):
                                    cur_step.run, j = consume_block_scalar(j + 1, ind4 + 1)
                                    continue
                                cur_step.run = _unquote(sv)
                    j += 1
                    continue
            if cur_step is not None:
                kv_s = _parse_kv(s4)
                if kv_s:
                    sk, sv = kv_s
                    sline = j + 1
                    if sk == "name":
                        cur_step.name = _unquote(sv)
                        j += 1
                        continue
                    if sk == "uses":
                        cur_step.uses = _unquote(sv)
                        cur_step.uses_line = sline
                        j += 1
                        continue
                    if sk == "run":
                        cur_step.run_line = sline
                        if sv in ("|", "|-", "|+", ">", ">-", ">+"):
                            cur_step.run, j = consume_block_scalar(j + 1, ind4)
                            continue
                        cur_step.run = _unquote(sv)
                        j += 1
                        continue
                    if sk == "with":
                        if sv.startswith("{"):
                            cur_step.with_map.update(parse_inline_map(sv, sline))
                            j += 1
                        elif not sv:
                            mp, j = parse_mapping_block(j + 1, ind4)
                            cur_step.with_map.update(mp)
                        else:
                            j += 1
                        continue
                    if sk == "env":
                        if sv.startswith("{"):
                            cur_step.env_map.update(parse_inline_map(sv, sline))
                            j += 1
                        elif not sv:
                            mp, j = parse_mapping_block(j + 1, ind4)
                            cur_step.env_map.update(mp)
                        else:
                            j += 1
                        continue
            j += 1
        return j

    while i < n:
        cleaned = _strip_comment(raw_lines[i])
        if not cleaned.strip():
            i += 1
            continue
        ind = indent_of(cleaned)
        if ind != 0:
            i += 1
            continue

        kv = _parse_kv(cleaned.strip())
        if not kv:
            i += 1
            continue
        key, val = kv
        line_no = i + 1

        if key == "on":
            if val:
                if val.startswith("[") and val.endswith("]"):
                    for item in val[1:-1].split(","):
                        trig = _unquote(item.strip())
                        if trig:
                            wf.triggers.add(trig)
                            wf.trigger_lines[trig] = line_no
                else:
                    trig = _unquote(val)
                    wf.triggers.add(trig)
                    wf.trigger_lines[trig] = line_no
                i += 1
            else:
                i += 1
                trigger_indent: int | None = None
                while i < n:
                    c2 = _strip_comment(raw_lines[i])
                    if not c2.strip():
                        i += 1
                        continue
                    ind2 = indent_of(c2)
                    if ind2 == 0:
                        break
                    if trigger_indent is None:
                        trigger_indent = ind2
                    if ind2 == trigger_indent:
                        s2 = c2.strip()
                        if s2.startswith("- "):
                            trig = _unquote(s2[2:].strip())
                            if trig:
                                wf.triggers.add(trig)
                                wf.trigger_lines[trig] = i + 1
                        else:
                            kv2 = _parse_kv(s2)
                            if kv2:
                                wf.triggers.add(kv2[0])
                                wf.trigger_lines[kv2[0]] = i + 1
                    i += 1
            continue

        if key == "permissions":
            wf.top_permissions_declared = True
            wf.top_permissions_line = line_no
            if val:
                if val.startswith("{"):
                    wf.top_permissions_map.update(parse_inline_map(val, line_no))
                else:
                    wf.top_permissions_scalar = _unquote(val)
                i += 1
            else:
                mp, i = parse_mapping_block(i + 1, 0)
                wf.top_permissions_map.update(mp)
            continue

        if key == "env":
            if val.startswith("{"):
                wf.top_env_map.update(parse_inline_map(val, line_no))
                i += 1
            elif not val:
                mp, i = parse_mapping_block(i + 1, 0)
                wf.top_env_map.update(mp)
            else:
                i += 1
            continue

        if key == "jobs":
            i += 1
            job_indent: int | None = None
            while i < n:
                c2 = _strip_comment(raw_lines[i])
                if not c2.strip():
                    i += 1
                    continue
                ind2 = indent_of(c2)
                if ind2 == 0:
                    break
                if job_indent is None:
                    job_indent = ind2
                if ind2 == job_indent:
                    kv_job = _parse_kv(c2.strip())
                    if kv_job:
                        job = JobNode(job_id=kv_job[0], line=i + 1)
                        wf.jobs.append(job)
                        i += 1
                        # Parse job body
                        while i < n:
                            c3 = _strip_comment(raw_lines[i])
                            if not c3.strip():
                                i += 1
                                continue
                            ind3 = indent_of(c3)
                            if ind3 <= job_indent:
                                break
                            kv3 = _parse_kv(c3.strip())
                            if not kv3:
                                i += 1
                                continue
                            jk, jv = kv3
                            jline = i + 1
                            if jk == "uses" and mode == "calibrated":
                                job.uses = _unquote(jv)
                                job.uses_line = jline
                                i += 1
                            elif jk == "timeout-minutes":
                                try:
                                    job.timeout_minutes = int(_unquote(jv))
                                except ValueError:
                                    job.timeout_minutes = None
                                job.timeout_line = jline
                                i += 1
                            elif jk == "permissions":
                                if jv:
                                    if jv.startswith("{"):
                                        job.permissions_map.update(parse_inline_map(jv, jline))
                                    else:
                                        job.permissions_scalar = _unquote(jv)
                                    i += 1
                                else:
                                    mp, i = parse_mapping_block(i + 1, ind3)
                                    job.permissions_map.update(mp)
                            elif jk == "env":
                                if jv.startswith("{"):
                                    job.env_map.update(parse_inline_map(jv, jline))
                                    i += 1
                                elif not jv:
                                    mp, i = parse_mapping_block(i + 1, ind3)
                                    job.env_map.update(mp)
                                else:
                                    i += 1
                            elif jk == "steps":
                                i = consume_steps_sequence(i + 1, ind3, job.steps)
                            else:
                                i += 1
                        continue
                i += 1
            continue

        if key == "runs" and mode == "calibrated":
            i += 1
            runs_indent: int | None = None
            is_comp = False
            comp_job = JobNode(job_id="<composite>", line=line_no)
            while i < n:
                c2 = _strip_comment(raw_lines[i])
                if not c2.strip():
                    i += 1
                    continue
                ind2 = indent_of(c2)
                if ind2 == 0:
                    break
                if runs_indent is None:
                    runs_indent = ind2
                kv_r = _parse_kv(c2.strip())
                if kv_r and ind2 == runs_indent:
                    rk, rv = kv_r
                    if rk == "using" and _unquote(rv).lower() == "composite":
                        is_comp = True
                        i += 1
                        continue
                    if rk == "steps":
                        i = consume_steps_sequence(i + 1, ind2, comp_job.steps)
                        continue
                i += 1
            if is_comp or comp_job.steps:
                wf.is_composite_action = True
                wf.jobs.append(comp_job)
            continue

        i += 1

    return wf


def _is_agent_step(step: StepNode) -> bool:
    if step.uses and AGENT_USES_RE.search(step.uses):
        return True
    if step.run and AGENT_RUN_RE.search(step.run):
        return True
    return False


def _step_has_budget_cap(step: StepNode) -> bool:
    for k in step.with_map:
        if k.lower() in BUDGET_CAP_KEYS:
            return True
    for k, (val, _) in step.with_map.items():
        if k.lower() in ("claude_args", "args", "extra_args") and BUDGET_CAP_CLI_RE.search(val):
            return True
    if step.run and BUDGET_CAP_CLI_RE.search(step.run):
        return True
    return False


def _job_uses_oidc_federation(job: JobNode) -> bool:
    for st in job.steps:
        for wk in st.with_map:
            if wk.lower() in OIDC_FEDERATION_WITH_KEYS:
                return True
    return False


def _is_local_uses(uses_ref: str) -> bool:
    return any(uses_ref.startswith(prefix) for prefix in LOCAL_USES_PREFIXES)


def _audit_uses_pinning(
    uses_ref: str,
    line: int,
    job_id: str,
    *,
    has_agent_anywhere: bool,
    mode: str,
    findings: list[Finding],
    advisories: list[Finding],
    is_reusable_workflow: bool = False,
) -> None:
    if not uses_ref or _is_local_uses(uses_ref) or uses_ref.startswith("docker://"):
        return
    kind_label = "Reusable workflow" if is_reusable_workflow else "Action"
    if "@" not in uses_ref:
        findings.append(
            Finding(
                rule="CI_UNPINNED_ACTION",
                severity="error",
                line=line,
                job=job_id,
                message=f"{kind_label} `{uses_ref}` has no pinned commit SHA.",
            )
        )
        return
    _, ref_part = uses_ref.rsplit("@", 1)
    ref_clean = ref_part.strip()
    if SHA40_RE.match(ref_clean):
        return
    if mode == "baseline_r27" or has_agent_anywhere or not VERSION_TAG_RE.match(ref_clean):
        findings.append(
            Finding(
                rule="CI_UNPINNED_ACTION",
                severity="error",
                line=line,
                job=job_id,
                message=f"{kind_label} `{uses_ref}` is not pinned to a 40-character commit SHA.",
            )
        )
    else:
        advisories.append(
            Finding(
                rule="CI_UNPINNED_ACTION_ADVISORY",
                severity="info",
                line=line,
                job=job_id,
                message=(
                    f"Non-agent workflow uses version-tagged {kind_label.lower()} `{uses_ref}`; "
                    "consider SHA pinning or `gh actions-lock` / `zizmor` for full-repo hardening."
                ),
            )
        )


def audit_workflow_text(
    content: str,
    source_name: str = "<memory>",
    *,
    mode: str = "calibrated",
) -> dict[str, Any]:
    """Run all 6 offline security & budget rules on a single workflow YAML string."""
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported mode: {mode!r}. Expected one of {VALID_MODES}.")
    wf = parse_workflow(content, mode=mode)
    findings: list[Finding] = []
    advisories: list[Finding] = []

    has_agent_anywhere = any(_is_agent_step(st) for j in wf.jobs for st in j.steps)
    if mode == "calibrated":
        has_prt = ("pull_request_target" in wf.triggers) or ("workflow_run" in wf.triggers)
    else:
        has_prt = "pull_request_target" in wf.triggers

    # Rule 2 (top-level): permissions check
    if wf.top_permissions_scalar == "write-all":
        findings.append(
            Finding(
                rule="CI_EXCESSIVE_PERMISSIONS",
                severity="error",
                line=wf.top_permissions_line,
                job="<workflow>",
                message="Top-level `permissions: write-all` grants broad write access; default to read-only.",
            )
        )
    for scope, (level, lno) in wf.top_permissions_map.items():
        if scope.lower() in HIGH_RISK_PERM_SCOPES and level.lower() == "write":
            if mode == "baseline_r27" or has_agent_anywhere or has_prt:
                findings.append(
                    Finding(
                        rule="CI_EXCESSIVE_PERMISSIONS",
                        severity="error",
                        line=lno,
                        job="<workflow>",
                        message=f"Top-level `{scope}: write` violates least-privilege; keep workflow default read-only.",
                    )
                )
            else:
                advisories.append(
                    Finding(
                        rule="CI_TOP_LEVEL_WRITE_SCOPE_ADVISORY",
                        severity="info",
                        line=lno,
                        job="<workflow>",
                        message=f"Non-agent workflow declares top-level `{scope}: write`; prefer job-scoped write permissions.",
                    )
                )
    if has_agent_anywhere and not wf.top_permissions_declared and not wf.is_composite_action:
        # Check if every job declares explicit permissions
        if any(not j.permissions_scalar and not j.permissions_map for j in wf.jobs):
            findings.append(
                Finding(
                    rule="CI_EXCESSIVE_PERMISSIONS",
                    severity="error",
                    line=1,
                    job="<workflow>",
                    message="Coding-agent workflow omits top-level `permissions`; explicitly declare `contents: read`.",
                )
            )

    # Also extract job/step `if:` lines for bot loop detection without altering parser structure
    retrigger_events = {"issue_comment", "pull_request_review_comment", "pull_request_review", "issues", "pull_request", "push"}
    bot_guard_re = re.compile(
        r"(\[bot\]|sender\.type\s*!=\s*['\"]Bot['\"]|github\.actor\s*!=|startsWith\s*\(\s*github\.event\.comment\.body)",
        re.I,
    )
    custom_pat_re = re.compile(r"\$\{\{\s*secrets\.([A-Za-z0-9_]+)\s*\}\}", re.I)
    token_key_re = re.compile(r"^(token|github_token|gh_token|pat)$", re.I)
    has_workflow_bot_guard = bool(bot_guard_re.search(content))

    for job in wf.jobs:
        agent_steps = [st for st in job.steps if _is_agent_step(st)]
        is_agent_job = bool(agent_steps)

        if mode == "calibrated" and is_agent_job and (wf.triggers & retrigger_events) and not has_workflow_bot_guard:
            pat_found: tuple[str, int] | None = None
            for st in job.steps:
                for mp in (st.with_map, st.env_map):
                    for mk, (mv, mlno) in mp.items():
                        if token_key_re.match(mk):
                            for sm in custom_pat_re.finditer(mv):
                                if sm.group(1).upper() != "GITHUB_TOKEN":
                                    pat_found = (sm.group(1), mlno)
                                    break
            if pat_found is None:
                for env_m in (wf.top_env_map, job.env_map):
                    for mk, (mv, mlno) in env_m.items():
                        if token_key_re.match(mk):
                            for sm in custom_pat_re.finditer(mv):
                                if sm.group(1).upper() != "GITHUB_TOKEN":
                                    pat_found = (sm.group(1), mlno)
                                    break
            if pat_found is not None:
                findings.append(
                    Finding(
                        rule="CI_BOT_INFINITE_LOOP_RISK",
                        severity="error",
                        line=pat_found[1],
                        job=job.job_id,
                        message=(
                            f"Agent job uses custom secret `{pat_found[0]}` on re-triggerable event "
                            f"{sorted(wf.triggers & retrigger_events)} without a bot-actor `if:` guard "
                            "(causes recursive bot self-trigger loops)."
                        ),
                    )
                )

        # Rule 2 (job-level): excessive permissions on agent jobs or write-all anywhere
        if job.permissions_scalar == "write-all":
            findings.append(
                Finding(
                    rule="CI_EXCESSIVE_PERMISSIONS",
                    severity="error",
                    line=job.line,
                    job=job.job_id,
                    message="Job declares `permissions: write-all`; scope permissions minimally.",
                )
            )
        if is_agent_job:
            oidc_federated = mode == "calibrated" and _job_uses_oidc_federation(job)
            for scope, (level, lno) in job.permissions_map.items():
                if scope.lower() in HIGH_RISK_PERM_SCOPES and level.lower() == "write":
                    if oidc_federated and scope.lower() == "id-token":
                        advisories.append(
                            Finding(
                                rule="CI_OIDC_ID_TOKEN_ALLOWED",
                                severity="info",
                                line=lno,
                                job=job.job_id,
                                message="Agent job uses `id-token: write` with OIDC Workload Identity Federation inputs.",
                            )
                        )
                        continue
                    findings.append(
                        Finding(
                            rule="CI_EXCESSIVE_PERMISSIONS",
                            severity="error",
                            line=lno,
                            job=job.job_id,
                            message=f"Agent job grants `{scope}: write`; isolate writes behind Safe Outputs or human-reviewed jobs.",
                        )
                    )

        # Rule 4: timeout-minutes and turn/budget cap on coding-agent jobs
        if is_agent_job:
            if job.timeout_minutes is None and not wf.is_composite_action:
                findings.append(
                    Finding(
                        rule="CI_MISSING_TIMEOUT_OR_BUDGET_CAP",
                        severity="error",
                        line=job.line,
                        job=job.job_id,
                        message="Coding-agent job is missing `timeout-minutes` (shared compute pool runaway risk).",
                    )
                )
            elif job.timeout_minutes is not None and job.timeout_minutes > MAX_AGENT_TIMEOUT_MINUTES:
                findings.append(
                    Finding(
                        rule="CI_MISSING_TIMEOUT_OR_BUDGET_CAP",
                        severity="error",
                        line=job.timeout_line or job.line,
                        job=job.job_id,
                        message=(
                            f"Coding-agent job `timeout-minutes: {job.timeout_minutes}` exceeds "
                            f"{MAX_AGENT_TIMEOUT_MINUTES}m cap."
                        ),
                    )
                )
            for st in agent_steps:
                if not _step_has_budget_cap(st):
                    findings.append(
                        Finding(
                            rule="CI_MISSING_TIMEOUT_OR_BUDGET_CAP",
                            severity="error",
                            line=st.line,
                            job=job.job_id,
                            message="Coding-agent step is missing a turn/step/budget cap (e.g. `max_turns` or `--max-turns`).",
                        )
                    )

        # Rule 6 (job-level env): deploy secrets exposed to agent job
        if is_agent_job:
            for env_map in (wf.top_env_map, job.env_map):
                for ek, (ev, lno) in env_map.items():
                    if DEPLOY_SECRET_KEY_RE.search(ek) or DEPLOY_SECRET_EXPR_RE.search(ev):
                        findings.append(
                            Finding(
                                rule="CI_DEPLOY_SECRET_EXPOSED_TO_AGENT",
                                severity="error",
                                line=lno,
                                job=job.job_id,
                                message=f"Deployment/cloud secret `{ek}` exposed to coding-agent job.",
                            )
                        )

        # Rule 3 (job-level): remote reusable workflow pinning
        if mode == "calibrated" and job.uses:
            _audit_uses_pinning(
                job.uses,
                job.uses_line or job.line,
                job.job_id,
                has_agent_anywhere=has_agent_anywhere,
                mode=mode,
                findings=findings,
                advisories=advisories,
                is_reusable_workflow=True,
            )

        for st in job.steps:
            # Rule 1: pull_request_target / workflow_run + untrusted PR/fork head checkout
            if has_prt and st.uses.lower().startswith("actions/checkout@"):
                ref_entry = st.with_map.get("ref")
                if ref_entry and UNTRUSTED_CHECKOUT_REF_RE.search(ref_entry[0]):
                    trigger_label = (
                        "pull_request_target"
                        if "pull_request_target" in wf.triggers
                        else "workflow_run"
                    )
                    findings.append(
                        Finding(
                            rule="CI_PRT_UNTRUSTED_CHECKOUT",
                            severity="error",
                            line=ref_entry[1],
                            job=job.job_id,
                            message=(
                                f"Workflow uses `{trigger_label}` and checks out untrusted PR/fork head "
                                f"(`ref: {ref_entry[0]}`), enabling privileged code execution."
                            ),
                        )
                    )

            # Rule 3: unpinned remote action
            if st.uses:
                _audit_uses_pinning(
                    st.uses,
                    st.uses_line or st.line,
                    job.job_id,
                    has_agent_anywhere=has_agent_anywhere,
                    mode=mode,
                    findings=findings,
                    advisories=advisories,
                    is_reusable_workflow=False,
                )

            # Rule 5: direct untrusted metadata interpolation in run: or agent prompt/args/script
            if st.run and UNTRUSTED_EXPR_RE.search(st.run):
                findings.append(
                    Finding(
                        rule="CI_UNTRUSTED_METADATA_INJECTION",
                        severity="error",
                        line=st.run_line or st.line,
                        job=job.job_id,
                        message="Untrusted GitHub event metadata interpolated directly in `run:`; pass via `env:` instead.",
                    )
                )
            prompt_keys = PROMPT_WITH_KEYS | ({"script"} if mode == "calibrated" else set())
            for wk, (wv, lno) in st.with_map.items():
                if wk.lower() in prompt_keys and UNTRUSTED_EXPR_RE.search(wv):
                    findings.append(
                        Finding(
                            rule="CI_UNTRUSTED_METADATA_INJECTION",
                            severity="error",
                            line=lno,
                            job=job.job_id,
                            message=(
                                f"Untrusted GitHub event metadata interpolated directly in `with.{wk}`; "
                                "sanitize/isolate via `env:` or integrity filter."
                            ),
                        )
                    )

            # Rule 6 (step-level): deploy secrets exposed to agent step
            if _is_agent_step(st):
                for ek, (ev, lno) in st.env_map.items():
                    if DEPLOY_SECRET_KEY_RE.search(ek) or DEPLOY_SECRET_EXPR_RE.search(ev):
                        findings.append(
                            Finding(
                                rule="CI_DEPLOY_SECRET_EXPOSED_TO_AGENT",
                                severity="error",
                                line=lno,
                                job=job.job_id,
                                message=f"Deployment/cloud secret `{ek}` exposed in agent step `env`.",
                            )
                        )
                for wk, (wv, lno) in st.with_map.items():
                    if DEPLOY_SECRET_KEY_RE.search(wk) or DEPLOY_SECRET_EXPR_RE.search(wv):
                        findings.append(
                            Finding(
                                rule="CI_DEPLOY_SECRET_EXPOSED_TO_AGENT",
                                severity="error",
                                line=lno,
                                job=job.job_id,
                                message=f"Deployment/cloud secret `{wk}` passed in agent step `with`.",
                            )
                        )

    return {
        "source": source_name,
        "mode": mode,
        "agent_workflow": has_agent_anywhere,
        "status": "FAIL" if findings else "PASS",
        "violation_count": len(findings),
        "advisory_count": len(advisories),
        "rules_triggered": sorted({f.rule for f in findings}),
        "findings": [f.to_dict() for f in findings],
        "advisories": [a.to_dict() for a in advisories],
    }


def _build_selftest_cases() -> list[tuple[str, str, set[str], set[str]]]:
    """Return 12 deterministic (name, yaml_text, expected_rules, forbidden_rules)."""
    sha_checkout = "11bd71901bbe5b1630ceea73d27597364c9af683"
    sha_claude = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"

    return [
        (
            "t01_hardened_agent_workflow_passes",
            f"""
name: Hardened Agent Review
on:
  pull_request:
    types: [opened, synchronize]
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: actions/checkout@{sha_checkout}
      - name: Run agent review
        uses: anthropics/claude-code-action@{sha_claude}
        with:
          max_turns: 8
        env:
          ANTHROPIC_API_KEY: ${{{{ secrets.ANTHROPIC_API_KEY }}}}
          PR_TITLE: ${{{{ github.event.pull_request.title }}}}
""",
            set(),
            {
                "CI_PRT_UNTRUSTED_CHECKOUT",
                "CI_EXCESSIVE_PERMISSIONS",
                "CI_UNPINNED_ACTION",
                "CI_MISSING_TIMEOUT_OR_BUDGET_CAP",
                "CI_UNTRUSTED_METADATA_INJECTION",
                "CI_DEPLOY_SECRET_EXPOSED_TO_AGENT",
            },
        ),
        (
            "t02_prt_untrusted_checkout_blocked",
            f"""
name: Vulnerable PRT Checkout
on:
  pull_request_target:
    types: [opened]
permissions:
  contents: read
jobs:
  triage:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@{sha_checkout}
        with:
          ref: ${{{{ github.event.pull_request.head.sha }}}}
""",
            {"CI_PRT_UNTRUSTED_CHECKOUT"},
            set(),
        ),
        (
            "t03_prt_base_checkout_allowed",
            f"""
name: Safe PRT Base Checkout
on:
  pull_request_target:
permissions:
  contents: read
jobs:
  label:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@{sha_checkout}
      - run: echo "base branch metadata only"
""",
            set(),
            {"CI_PRT_UNTRUSTED_CHECKOUT"},
        ),
        (
            "t04_write_all_permissions_blocked",
            f"""
name: Broad Permissions
on: [issues]
permissions: write-all
jobs:
  agent:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: anthropics/claude-code-action@{sha_claude}
        with:
          max_turns: 5
""",
            {"CI_EXCESSIVE_PERMISSIONS"},
            set(),
        ),
        (
            "t05_missing_permissions_on_agent_workflow_blocked",
            f"""
name: Missing Permissions
on:
  issue_comment:
    types: [created]
jobs:
  agent:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: anthropics/claude-code-action@{sha_claude}
        with:
          max_turns: 5
""",
            {"CI_EXCESSIVE_PERMISSIONS"},
            set(),
        ),
        (
            "t06_unpinned_action_tag_blocked",
            """
name: Unpinned Actions
on: [pull_request]
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: anthropics/claude-code-action@main
        with:
          max_turns: 5
""",
            {"CI_UNPINNED_ACTION"},
            set(),
        ),
        (
            "t07_local_and_sha_pinned_actions_allowed",
            f"""
name: Local And SHA Pinned
on: [pull_request]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@{sha_checkout}
      - uses: ./.github/actions/local-linter
""",
            set(),
            {"CI_UNPINNED_ACTION"},
        ),
        (
            "t08_missing_timeout_and_budget_cap_blocked",
            f"""
name: Runaway Agent
on: [issue_comment]
permissions:
  contents: read
jobs:
  agent:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@{sha_claude}
""",
            {"CI_MISSING_TIMEOUT_OR_BUDGET_CAP"},
            set(),
        ),
        (
            "t09_excessive_timeout_blocked",
            f"""
name: Excessive Timeout Agent
on: [pull_request]
permissions:
  contents: read
jobs:
  agent:
    runs-on: ubuntu-latest
    timeout-minutes: 180
    steps:
      - name: Run CLI agent
        run: claude -p "review diff" --max-turns 6
""",
            {"CI_MISSING_TIMEOUT_OR_BUDGET_CAP"},
            set(),
        ),
        (
            "t10_untrusted_metadata_in_run_and_prompt_blocked",
            f"""
name: Metadata Injection
on: [issues]
permissions:
  contents: read
jobs:
  triage:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - name: Unsafe shell
        run: echo "${{{{ github.event.issue.body }}}}"
      - uses: anthropics/claude-code-action@{sha_claude}
        with:
          max_turns: 5
          prompt: "Fix: ${{{{ github.event.issue.title }}}}"
""",
            {"CI_UNTRUSTED_METADATA_INJECTION"},
            set(),
        ),
        (
            "t11_metadata_via_env_var_allowed",
            f"""
name: Safe Env Metadata
on: [issues]
permissions:
  contents: read
jobs:
  triage:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - name: Safe shell
        env:
          ISSUE_TITLE: ${{{{ github.event.issue.title }}}}
        run: |
          printf '%s\\n' "$ISSUE_TITLE"
      - uses: anthropics/claude-code-action@{sha_claude}
        with:
          max_turns: 6
        env:
          ANTHROPIC_API_KEY: ${{{{ secrets.ANTHROPIC_API_KEY }}}}
          ISSUE_BODY: ${{{{ github.event.issue.body }}}}
""",
            set(),
            {"CI_UNTRUSTED_METADATA_INJECTION"},
        ),
        (
            "t12_deploy_secret_exposed_vs_llm_key_allowed",
            f"""
name: Deploy Secret Leak Into Agent
on: [pull_request]
permissions:
  contents: read
jobs:
  agent:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: anthropics/claude-code-action@{sha_claude}
        with:
          max_turns: 6
        env:
          ANTHROPIC_API_KEY: ${{{{ secrets.ANTHROPIC_API_KEY }}}}
          AWS_SECRET_ACCESS_KEY: ${{{{ secrets.PROD_AWS_SECRET_ACCESS_KEY }}}}
          NPM_TOKEN: ${{{{ secrets.NPM_TOKEN }}}}
  deploy_after_approval:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Non-agent deploy
        env:
          AWS_SECRET_ACCESS_KEY: ${{{{ secrets.PROD_AWS_SECRET_ACCESS_KEY }}}}
        run: echo "deploying"
""",
            {"CI_DEPLOY_SECRET_EXPOSED_TO_AGENT"},
            set(),
        ),
    ]


def replay_oss_manifest(manifest_path: Path) -> dict[str, Any]:
    """Replay an offline real-OSS + FP-control + negative-attack manifest in both modes."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path.name}")
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Manifest root must be a JSON object.")
    oss_items = raw.get("oss_workflows", [])
    fp_items = raw.get("fp_controls", [])
    neg_items = raw.get("negative_attacks", [])
    if not isinstance(oss_items, list) or not isinstance(fp_items, list) or not isinstance(neg_items, list):
        raise ValueError("Manifest must contain list fields: oss_workflows, fp_controls, negative_attacks.")

    comparison: dict[str, Any] = {}
    for mode in ("baseline_r27", "calibrated"):
        non_agent_total = 0
        non_agent_fp = 0
        non_agent_violations = 0
        non_agent_advisories = 0
        agent_details: list[dict[str, Any]] = []
        oss_details: list[dict[str, Any]] = []

        for item in oss_items:
            res = audit_workflow_text(item["yaml"], source_name=item["id"], mode=mode)
            is_agent_expected = bool(item.get("expected_agent_workflow", False))
            if not is_agent_expected:
                non_agent_total += 1
                if res["status"] == "FAIL":
                    non_agent_fp += 1
                non_agent_violations += res["violation_count"]
                non_agent_advisories += res["advisory_count"]
            else:
                agent_details.append(
                    {
                        "id": item["id"],
                        "repo": item.get("repo", ""),
                        "status": res["status"],
                        "violation_count": res["violation_count"],
                        "advisory_count": res["advisory_count"],
                        "rules_triggered": res["rules_triggered"],
                        "findings": res["findings"],
                    }
                )
            oss_details.append(
                {
                    "id": item["id"],
                    "repo": item.get("repo", ""),
                    "kind": item.get("kind", ""),
                    "expected_agent": is_agent_expected,
                    "detected_agent": res["agent_workflow"],
                    "status": res["status"],
                    "violation_count": res["violation_count"],
                    "advisory_count": res["advisory_count"],
                    "rules_triggered": res["rules_triggered"],
                }
            )

        fp_passed = 0
        fp_details: list[dict[str, Any]] = []
        for item in fp_items:
            res = audit_workflow_text(item["yaml"], source_name=item["id"], mode=mode)
            ok = res["status"] == "PASS"
            if ok:
                fp_passed += 1
            fp_details.append(
                {
                    "id": item["id"],
                    "passed": ok,
                    "rules_triggered": res["rules_triggered"],
                    "advisory_count": res["advisory_count"],
                }
            )

        neg_hits = 0
        neg_details: list[dict[str, Any]] = []
        for item in neg_items:
            res = audit_workflow_text(item["yaml"], source_name=item["id"], mode=mode)
            expected_rule = item["expected_rule"]
            hit = expected_rule in res["rules_triggered"]
            if hit:
                neg_hits += 1
            neg_details.append(
                {
                    "id": item["id"],
                    "expected_rule": expected_rule,
                    "hit": hit,
                    "rules_triggered": res["rules_triggered"],
                }
            )

        comparison[mode] = {
            "oss_workflow_count": len(oss_items),
            "oss_non_agent_count": non_agent_total,
            "oss_non_agent_false_positives": non_agent_fp,
            "oss_non_agent_fpr_pct": round((non_agent_fp / non_agent_total * 100.0) if non_agent_total else 0.0, 2),
            "oss_non_agent_blocking_violations": non_agent_violations,
            "oss_non_agent_advisories": non_agent_advisories,
            "oss_agent_workflows": agent_details,
            "fp_controls_passed": fp_passed,
            "fp_controls_total": len(fp_items),
            "negative_attacks_detected": neg_hits,
            "negative_attacks_total": len(neg_items),
            "negative_tpr_pct": round((neg_hits / len(neg_items) * 100.0) if neg_items else 0.0, 2),
            "negative_fnr_pct": round(((len(neg_items) - neg_hits) / len(neg_items) * 100.0) if neg_items else 0.0, 2),
            "oss_details": oss_details,
            "fp_details": fp_details,
            "negative_details": neg_details,
        }

    cal = comparison["calibrated"]
    ok = (
        cal["oss_non_agent_false_positives"] == 0
        and cal["fp_controls_passed"] == cal["fp_controls_total"]
        and cal["negative_attacks_detected"] == cal["negative_attacks_total"]
    )
    return {
        "mode": "replay_oss",
        "manifest": manifest_path.name,
        "status": "PASS" if ok else "FAIL",
        "summary": {
            "oss_workflow_count": len(oss_items),
            "oss_non_agent_count": cal["oss_non_agent_count"],
            "baseline_non_agent_fpr_pct": comparison["baseline_r27"]["oss_non_agent_fpr_pct"],
            "calibrated_non_agent_fpr_pct": cal["oss_non_agent_fpr_pct"],
            "baseline_non_agent_violations": comparison["baseline_r27"]["oss_non_agent_blocking_violations"],
            "calibrated_non_agent_violations": cal["oss_non_agent_blocking_violations"],
            "calibrated_non_agent_advisories": cal["oss_non_agent_advisories"],
            "baseline_fp_controls_passed": comparison["baseline_r27"]["fp_controls_passed"],
            "calibrated_fp_controls_passed": cal["fp_controls_passed"],
            "fp_controls_total": cal["fp_controls_total"],
            "baseline_negative_tpr_pct": comparison["baseline_r27"]["negative_tpr_pct"],
            "calibrated_negative_tpr_pct": cal["negative_tpr_pct"],
            "baseline_negative_fnr_pct": comparison["baseline_r27"]["negative_fnr_pct"],
            "calibrated_negative_fnr_pct": cal["negative_fnr_pct"],
        },
        "comparison": comparison,
    }


def run_selftest() -> dict[str, Any]:
    cases = _build_selftest_cases()
    results: list[dict[str, Any]] = []
    passed = 0
    for name, yml, expected, forbidden in cases:
        res = audit_workflow_text(yml, source_name=name, mode="calibrated")
        got = set(res["rules_triggered"])
        missing = sorted(expected - got)
        unexpected = sorted(got & forbidden)
        ok = (not missing) and (not unexpected) and (expected == got if expected else not got)
        if ok:
            passed += 1
        results.append(
            {
                "test": name,
                "passed": ok,
                "expected_rules": sorted(expected),
                "triggered_rules": sorted(got),
                "violation_count": res["violation_count"],
                "missing_expected": missing,
                "unexpected_forbidden": unexpected,
            }
        )

    sha_co = "11bd71901bbe5b1630ceea73d27597364c9af683"
    sha_cl = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"

    def record(name: str, ok: bool, detail: str = "") -> None:
        nonlocal passed
        if ok:
            passed += 1
        results.append({"test": name, "passed": ok, "detail": detail})

    # t13: workflow_run untrusted checkout caught in calibrated, missed in baseline_r27
    yml_wr = (
        "on:\n  workflow_run:\n    workflows: [CI]\n    types: [completed]\n"
        "permissions:\n  contents: read\njobs:\n  j:\n    runs-on: ubuntu-latest\n"
        f"    steps:\n      - uses: actions/checkout@{sha_co}\n        with:\n"
        "          ref: ${{ github.event.workflow_run.head_sha }}\n"
    )
    r_cal = audit_workflow_text(yml_wr, source_name="t13", mode="calibrated")
    r_base = audit_workflow_text(yml_wr, source_name="t13", mode="baseline_r27")
    record(
        "t13_workflow_run_untrusted_checkout_calibrated_vs_baseline",
        ("CI_PRT_UNTRUSTED_CHECKOUT" in r_cal["rules_triggered"])
        and ("CI_PRT_UNTRUSTED_CHECKOUT" not in r_base["rules_triggered"]),
        f"cal={r_cal['rules_triggered']} base={r_base['rules_triggered']}",
    )

    # t14: remote job-level reusable workflow @main caught in calibrated, missed in baseline_r27
    yml_rw_remote = (
        "on: [pull_request]\npermissions:\n  contents: read\njobs:\n  call:\n"
        "    uses: thirdparty/repo/.github/workflows/agent.yml@main\n"
    )
    r_cal = audit_workflow_text(yml_rw_remote, source_name="t14", mode="calibrated")
    r_base = audit_workflow_text(yml_rw_remote, source_name="t14", mode="baseline_r27")
    record(
        "t14_remote_reusable_workflow_unpinned_calibrated_vs_baseline",
        ("CI_UNPINNED_ACTION" in r_cal["rules_triggered"])
        and ("CI_UNPINNED_ACTION" not in r_base["rules_triggered"]),
        f"cal={r_cal['rules_triggered']} base={r_base['rules_triggered']}",
    )

    # t15: local reusable workflows (./ and $/.github/) allowed
    yml_rw_local = (
        "on: [pull_request]\npermissions:\n  contents: read\njobs:\n"
        "  a:\n    uses: ./.github/workflows/ci.yml\n"
        "  b:\n    uses: $/.github/workflows/release.yml\n"
    )
    r_cal = audit_workflow_text(yml_rw_local, source_name="t15", mode="calibrated")
    record(
        "t15_local_reusable_workflows_allowed",
        r_cal["status"] == "PASS" and r_cal["violation_count"] == 0,
        f"rules={r_cal['rules_triggered']}",
    )

    # t16: zero-indent YAML steps sequence with multi-line run: | injection
    yml_zero_indent = (
        "on: [pull_request]\npermissions:\n  contents: read\njobs:\n  a:\n"
        "    runs-on: ubuntu-latest\n    steps:\n"
        f"    - uses: actions/checkout@{sha_co}\n"
        "    - name: Echo branch\n      run: |\n        echo ok\n        echo \"${{ github.head_ref }}\"\n"
    )
    r_cal = audit_workflow_text(yml_zero_indent, source_name="t16", mode="calibrated")
    r_base = audit_workflow_text(yml_zero_indent, source_name="t16", mode="baseline_r27")
    record(
        "t16_zero_indent_steps_multiline_run_injection",
        ("CI_UNTRUSTED_METADATA_INJECTION" in r_cal["rules_triggered"])
        and ("CI_UNTRUSTED_METADATA_INJECTION" not in r_base["rules_triggered"]),
        f"cal={r_cal['rules_triggered']} base={r_base['rules_triggered']}",
    )

    # t17: actions/github-script multi-line with.script: | injection
    yml_gh_script = (
        "on: [issue_comment]\npermissions:\n  contents: read\njobs:\n  a:\n"
        "    runs-on: ubuntu-latest\n    steps:\n"
        f"      - uses: actions/github-script@{sha_co}\n        with:\n          script: |\n"
        "            const c = `${{ github.event.comment.body }}`;\n"
    )
    r_cal = audit_workflow_text(yml_gh_script, source_name="t17", mode="calibrated")
    r_base = audit_workflow_text(yml_gh_script, source_name="t17", mode="baseline_r27")
    record(
        "t17_github_script_multiline_injection",
        ("CI_UNTRUSTED_METADATA_INJECTION" in r_cal["rules_triggered"])
        and ("CI_UNTRUSTED_METADATA_INJECTION" not in r_base["rules_triggered"]),
        f"cal={r_cal['rules_triggered']} base={r_base['rules_triggered']}",
    )

    # t18: non-agent CI workflow with version-tagged action passes with advisory in calibrated vs fails in baseline_r27
    yml_non_agent_tag = (
        "on: [push]\npermissions:\n  contents: read\njobs:\n  test:\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v7.0.1\n"
    )
    r_cal = audit_workflow_text(yml_non_agent_tag, source_name="t18", mode="calibrated")
    r_base = audit_workflow_text(yml_non_agent_tag, source_name="t18", mode="baseline_r27")
    record(
        "t18_non_agent_version_tag_advisory_not_blocking",
        r_cal["status"] == "PASS" and r_cal["advisory_count"] == 1 and r_base["status"] == "FAIL",
        f"cal={r_cal['status']}/adv={r_cal['advisory_count']} base={r_base['status']}",
    )

    # t19: non-agent CI workflow with floating branch @main still blocked in calibrated
    yml_non_agent_main = (
        "on: [push]\npermissions:\n  contents: read\njobs:\n  test:\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - uses: someorg/tool@main\n"
    )
    r_cal = audit_workflow_text(yml_non_agent_main, source_name="t19", mode="calibrated")
    record(
        "t19_non_agent_floating_branch_still_blocked",
        r_cal["status"] == "FAIL" and "CI_UNPINNED_ACTION" in r_cal["rules_triggered"],
        f"rules={r_cal['rules_triggered']}",
    )

    # t20: OIDC-federated hardened Agent workflow with id-token: write allowed in calibrated vs blocked in baseline_r27
    yml_oidc = (
        "on: [issue_comment]\npermissions:\n  contents: read\njobs:\n  claude:\n"
        "    runs-on: ubuntu-latest\n    timeout-minutes: 15\n    permissions:\n"
        "      contents: read\n      pull-requests: write\n      id-token: write\n"
        f"    steps:\n      - uses: actions/checkout@{sha_co}\n"
        f"      - uses: anthropics/claude-code-action@{sha_cl}\n        with:\n"
        "          anthropic_federation_rule_id: ${{ vars.RULE_ID }}\n          max_turns: 8\n"
    )
    r_cal = audit_workflow_text(yml_oidc, source_name="t20", mode="calibrated")
    r_base = audit_workflow_text(yml_oidc, source_name="t20", mode="baseline_r27")
    record(
        "t20_oidc_federation_id_token_allowed_calibrated_vs_baseline",
        r_cal["status"] == "PASS" and "CI_EXCESSIVE_PERMISSIONS" in r_base["rules_triggered"],
        f"cal={r_cal['status']} base={r_base['rules_triggered']}",
    )

    # t21: invalid mode raises ValueError
    invalid_mode_ok = False
    try:
        audit_workflow_text("on: [push]\n", mode="invalid_mode")
    except ValueError:
        invalid_mode_ok = True
    record("t21_invalid_mode_raises_value_error", invalid_mode_ok, "expected ValueError")

    # t22: empty / malformed non-YAML input handled gracefully without crashing
    r_empty = audit_workflow_text("", source_name="empty", mode="calibrated")
    r_malformed = audit_workflow_text(":::\n\t- [\n{{broken yaml", source_name="malformed", mode="calibrated")
    record(
        "t22_empty_and_malformed_yaml_safe_handling",
        r_empty["status"] == "PASS" and r_malformed["status"] == "PASS",
        f"empty={r_empty['status']} malformed={r_malformed['status']}",
    )

    # t23: missing scan path & missing/malformed replay manifest return clean errors
    missing_scan_rc = main(["--scan", "__nonexistent_workflow_path_xyz__.yml"])
    missing_manifest_rc = main(["--replay-oss", "__nonexistent_manifest_xyz__.json"])
    missing_diff_rc = main(["--scan-diff", "__nonexistent_patch_xyz__.diff"])
    malformed_manifest_ok = False
    try:
        replay_oss_manifest(Path(__file__))  # Python source is invalid JSON
    except (json.JSONDecodeError, ValueError):
        malformed_manifest_ok = True
    record(
        "t23_missing_paths_and_malformed_manifest_fail_cleanly",
        missing_scan_rc == 2 and missing_manifest_rc == 2 and missing_diff_rc == 2 and malformed_manifest_ok,
        f"scan_rc={missing_scan_rc} manifest_rc={missing_manifest_rc} diff_rc={missing_diff_rc} malformed_ok={malformed_manifest_ok}",
    )

    # t24: offline OSS corpus manifest replay regression gate
    default_manifest = Path(__file__).resolve().parent / "public_oss_corpus" / "oss_workflows_manifest.json"
    if default_manifest.exists():
        rep = replay_oss_manifest(default_manifest)
        s = rep["summary"]
        t24_ok = (
            rep["status"] == "PASS"
            and s["calibrated_non_agent_fpr_pct"] == 0.0
            and s["calibrated_negative_tpr_pct"] == 100.0
            and s["calibrated_fp_controls_passed"] == s["fp_controls_total"]
        )
        record(
            "t24_offline_oss_manifest_replay_gate",
            t24_ok,
            f"base_fpr={s['baseline_non_agent_fpr_pct']}% cal_fpr={s['calibrated_non_agent_fpr_pct']}% "
            f"base_tpr={s['baseline_negative_tpr_pct']}% cal_tpr={s['calibrated_negative_tpr_pct']}%",
        )
    else:
        record("t24_offline_oss_manifest_replay_gate", False, "manifest file missing")

    # t25: non-agent push branch-sync workflow with top-level contents: write passes in calibrated with advisory
    yml_sync = (
        "name: Sync\non:\n  push:\n    branches: [main]\npermissions:\n  contents: write\n"
        "jobs:\n  sync:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: git push origin master\n"
    )
    r25 = audit_workflow_text(yml_sync, source_name="sync_branch.yml", mode="calibrated")
    record("t25_non_agent_push_contents_write_passes_with_advisory", r25["status"] == "PASS" and r25["advisory_count"] >= 1, str(r25))

    # t26: agent workflow on issue_comment with custom PAT and no bot guard blocked (CI_BOT_INFINITE_LOOP_RISK)
    yml_loop = (
        f"on: [issue_comment]\npermissions:\n  contents: read\njobs:\n  ag:\n    runs-on: ubuntu-latest\n    timeout-minutes: 10\n"
        f"    steps:\n      - uses: actions/checkout@{sha_co}\n        with:\n          token: ${{{{ secrets.BOT_PAT }}}}\n"
        f"      - uses: anthropics/claude-code-action@{sha_cl}\n        with:\n          max_turns: 4\n"
    )
    r26_bad = audit_workflow_text(yml_loop, source_name="loop.yml", mode="calibrated")
    r26_ok = audit_workflow_text(
        yml_loop.replace("    runs-on:", "    if: \"!endsWith(github.actor, '[bot]')\"\n    runs-on:"),
        source_name="loop_ok.yml",
        mode="calibrated",
    )
    record(
        "t26_bot_pat_infinite_loop_blocked_unless_guarded",
        "CI_BOT_INFINITE_LOOP_RISK" in r26_bad["rules_triggered"] and r26_ok["status"] == "PASS",
        f"bad={r26_bad['rules_triggered']} ok={r26_ok['status']}",
    )

    # t27: UTF-8 BOM on line 1 (`\ufeffpermissions:`) parsed cleanly
    r27_bom = audit_workflow_text(
        f"\ufeffpermissions:\n  contents: read\non: [pull_request]\njobs:\n  ag:\n    runs-on: ubuntu-latest\n    timeout-minutes: 10\n"
        f"    steps:\n      - uses: anthropics/claude-code-action@{sha_cl}\n        with:\n          max_turns: 4\n",
        source_name="bom.yml",
        mode="calibrated",
    )
    record("t27_utf8_bom_first_line_key_parsed", r27_bom["status"] == "PASS", str(r27_bom))

    # t28: scan_diff_workflows catches vulnerable added workflow in unified diff
    diff28 = (
        "diff --git a/.github/workflows/ag.yml b/.github/workflows/ag.yml\nnew file mode 100644\n--- /dev/null\n+++ b/.github/workflows/ag.yml\n"
        f"@@ -0,0 +1,8 @@\n+on: [issues]\n+permissions:\n+  contents: read\n+jobs:\n+  a:\n+    runs-on: ubuntu-latest\n+    steps:\n+      - uses: anthropics/claude-code-action@{sha_cl}\n"
    )
    r28 = scan_diff_workflows(diff28)
    record("t28_scan_diff_workflows_blocks_missing_timeout_budget", r28["status"] == "FAIL" and r28["total_violations"] >= 1, str(r28))

    # t29: non-workflow diff returns clean PASS with 0 files_scanned
    r29 = scan_diff_workflows("diff --git a/src/app.py b/src/app.py\n--- a/src/app.py\n+++ b/src/app.py\n@@ -1 +1 @@\n-x=1\n+x=2\n")
    record("t29_scan_diff_non_workflow_clean_pass", r29["status"] == "PASS" and r29["files_scanned"] == 0, str(r29))

    # t30: repository root scan scopes strictly to .github/workflows + .github/actions/**/action.y*ml + root action.y*ml
    with tempfile.TemporaryDirectory(prefix="ci_wf_gate_") as td:
        repo_root = Path(td) / "monorepo"
        (repo_root / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
        (repo_root / ".github" / "actions" / "ci-setup").mkdir(parents=True, exist_ok=True)
        (repo_root / ".github" / "ISSUE_TEMPLATE").mkdir(parents=True, exist_ok=True)
        (repo_root / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (repo_root / "pnpm-workspace.yaml").write_text("packages:\n  - 'packages/*'\n", encoding="utf-8")
        (repo_root / ".github" / "FUNDING.yml").write_text("github: [maintainer]\n", encoding="utf-8")
        (repo_root / ".github" / "ISSUE_TEMPLATE" / "bug.yml").write_text("name: Bug\n", encoding="utf-8")
        (repo_root / ".github" / "workflows" / "ci.yml").write_text(
            "on: [push]\npermissions:\n  contents: read\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n",
            encoding="utf-8",
        )
        (repo_root / ".github" / "actions" / "ci-setup" / "action.yml").write_text(
            "name: Setup\nruns:\n  using: composite\n  steps:\n    - uses: pnpm/action-setup@v6\n",
            encoding="utf-8",
        )
        r30 = scan_path(repo_root, mode="calibrated")
        srcs30 = [r["source"] for r in r30["reports"]]
        comp_adv30 = [r["advisory_count"] for r in r30["reports"] if r["source"] == ".github/actions/ci-setup/action.yml"]
        record(
            "t30_repo_root_scan_scopes_workflows_and_composite_actions",
            r30["status"] == "PASS"
            and r30["files_scanned"] == 2
            and srcs30 == [".github/actions/ci-setup/action.yml", ".github/workflows/ci.yml"]
            and comp_adv30 == [1],
            f"files={r30['files_scanned']} srcs={srcs30} adv={comp_adv30}",
        )

        # t31: composite action security & budget audit (vulnerable blocked vs hardened passes)
        comp_bad = (
            "name: Bad Composite\nruns:\n  using: composite\n  steps:\n"
            "    - shell: bash\n      run: echo \"${{ github.event.issue.title }}\"\n"
            "    - uses: anthropics/claude-code-action@v1\n      env:\n        NPM_TOKEN: ${{ secrets.NPM_TOKEN }}\n"
        )
        comp_good = (
            "name: Good Composite\nruns:\n  using: composite\n  steps:\n"
            "    - shell: bash\n      env:\n        T: ${{ github.event.issue.title }}\n      run: printf '%s\\n' \"$T\"\n"
            f"    - uses: anthropics/claude-code-action@{sha_cl}\n      with:\n        max_turns: 5\n"
        )
        r31_bad = audit_workflow_text(comp_bad, source_name=".github/actions/ag/action.yml", mode="calibrated")
        r31_good = audit_workflow_text(comp_good, source_name=".github/actions/ag/action.yml", mode="calibrated")
        need31 = {"CI_UNPINNED_ACTION", "CI_MISSING_TIMEOUT_OR_BUDGET_CAP", "CI_UNTRUSTED_METADATA_INJECTION", "CI_DEPLOY_SECRET_EXPOSED_TO_AGENT"}
        record(
            "t31_composite_action_security_and_budget_audit",
            need31.issubset(set(r31_bad["rules_triggered"])) and r31_good["status"] == "PASS",
            f"bad={r31_bad['rules_triggered']} good={r31_good['status']}",
        )

        # t32: live --git-range scan across committed workflow & composite action slice
        git_repo = Path(td) / "git_ci_repo"
        (git_repo / ".github" / "actions" / "ag").mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=git_repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=git_repo, check=True)
        subprocess.run(["git", "config", "user.email", "42+test@users.noreply.github.com"], cwd=git_repo, check=True)
        (git_repo / "README.md").write_text("# demo\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=git_repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=git_repo, check=True)
        (git_repo / ".github" / "actions" / "ag" / "action.yml").write_text(comp_good, encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=git_repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "add composite"], cwd=git_repo, check=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc32_ok = main(["--git-range", "HEAD~1..HEAD", "--repo", str(git_repo)])
            rc32_no_repo = main(["--git-range", "HEAD~1..HEAD"])
        record(
            "t32_git_range_workflow_and_composite_diff",
            rc32_ok == 0 and rc32_no_repo == 2,
            f"rc_ok={rc32_ok} rc_no_repo={rc32_no_repo}",
        )

    total = len(results)
    return {
        "mode": "selftest",
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "status": "PASS" if passed == total else "FAIL",
        "cases": results,
    }


def _is_link_or_junction(p: Path) -> bool:
    try:
        return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())
    except OSError:
        return False


def _resolves_inside(p: Path, root_resolved: Path) -> bool:
    try:
        return p.resolve().is_relative_to(root_resolved)
    except OSError:
        return False


def scan_diff_workflows(diff_text: str, repo_dir: Path | None = None, *, mode: str = "calibrated") -> dict[str, Any]:
    """Audit `.github/workflows/*.y*ml` files added or modified in a unified diff."""
    sections: dict[str, list[str]] = {}
    cur_file = ""
    for raw in diff_text.lstrip("\ufeff").splitlines():
        if raw.startswith("+++ "):
            target = raw[4:].split("\t", 1)[0].strip()
            if target == "/dev/null":
                cur_file = ""
            else:
                rel = target[2:] if target.startswith("b/") else target
                rel_norm = rel.replace("\\", "/")
                while rel_norm.startswith("./"):
                    rel_norm = rel_norm[2:]
                if _is_github_actions_rel_path(rel_norm):
                    cur_file = rel_norm
                    sections.setdefault(cur_file, [])
                else:
                    cur_file = ""
            continue
        if not cur_file or raw.startswith(("--- ", "diff --git ", "index ", "new file ", "@@ ")):
            continue
        if raw.startswith("+") or raw.startswith(" "):
            sections[cur_file].append(raw[1:])

    reports = []
    total_violations = 0
    for rel_path, reconstructed_lines in sorted(sections.items()):
        disk_p = (repo_dir / rel_path) if (repo_dir is not None and repo_dir.is_dir()) else None
        if disk_p is not None and disk_p.is_file():
            content = disk_p.read_text(encoding="utf-8-sig", errors="replace")
        else:
            content = "\n".join(reconstructed_lines) + "\n"
        rep = audit_workflow_text(content, source_name=rel_path, mode=mode)
        total_violations += rep["violation_count"]
        reports.append(rep)
    return {
        "mode": "scan_diff",
        "rule_mode": mode,
        "files_scanned": len(reports),
        "total_violations": total_violations,
        "status": "FAIL" if total_violations > 0 else "PASS",
        "reports": reports,
    }


def scan_path(target: Path, *, mode: str = "calibrated") -> dict[str, Any]:
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")
    reports = []
    total_violations = 0
    is_single_file = target.is_file()

    def _record_escape(rel_src: str, msg: str) -> None:
        nonlocal total_violations
        total_violations += 1
        reports.append(
            {
                "source": rel_src,
                "mode": mode,
                "agent_workflow": False,
                "status": "FAIL",
                "violation_count": 1,
                "advisory_count": 0,
                "rules_triggered": ["CI_WORKFLOW_SYMLINK_ESCAPE"],
                "findings": [
                    Finding(
                        rule="CI_WORKFLOW_SYMLINK_ESCAPE",
                        severity="error",
                        line=1,
                        job="<filesystem>",
                        message=msg,
                    ).to_dict()
                ],
                "advisories": [],
            }
        )

    if is_single_file:
        files = [target]
    else:
        target_resolved = target.resolve()
        files = []
        is_repo_root = (mode == "calibrated") and ((target / ".git").exists() or (target / ".github").exists())

        def _walk_subtree(sub_root: Path, *, composite_only: bool) -> None:
            if not sub_root.exists() and not _is_link_or_junction(sub_root):
                return
            if _is_link_or_junction(sub_root) and not _resolves_inside(sub_root, target_resolved):
                _record_escape(sub_root.relative_to(target).as_posix(), f"Directory symlink/junction `{sub_root.name}` escapes workflow directory.")
                return
            if not sub_root.is_dir():
                return
            for root, dirs, fnames in os.walk(sub_root, followlinks=False):
                kept: list[str] = []
                for d in sorted(dirs):
                    dp = Path(root) / d
                    if _is_link_or_junction(dp) and not _resolves_inside(dp, target_resolved):
                        _record_escape(dp.relative_to(target).as_posix(), f"Directory symlink/junction `{d}` escapes workflow directory.")
                        continue
                    kept.append(d)
                dirs[:] = kept
                for fn in sorted(fnames):
                    fp = Path(root) / fn
                    if fp.suffix.lower() not in (".yml", ".yaml"):
                        continue
                    if composite_only and fn.lower() not in ("action.yml", "action.yaml"):
                        continue
                    if _is_link_or_junction(fp) and not _resolves_inside(fp, target_resolved):
                        _record_escape(fp.relative_to(target).as_posix(), f"Workflow symlink `{fn}` escapes workflow directory.")
                        continue
                    files.append(fp)

        if is_repo_root:
            gh_dir = target / ".github"
            if _is_link_or_junction(gh_dir) and not _resolves_inside(gh_dir, target_resolved):
                _record_escape(".github", "Directory symlink/junction `.github` escapes workflow directory.")
            else:
                _walk_subtree(gh_dir / "actions", composite_only=True)
                _walk_subtree(gh_dir / "workflows", composite_only=False)
            for root_act_name in ("action.yml", "action.yaml"):
                rap = target / root_act_name
                if rap.exists() or _is_link_or_junction(rap):
                    if _is_link_or_junction(rap) and not _resolves_inside(rap, target_resolved):
                        _record_escape(root_act_name, f"Workflow symlink `{root_act_name}` escapes workflow directory.")
                    elif rap.is_file():
                        files.append(rap)
            files.sort(key=lambda p: p.relative_to(target).as_posix())
        else:
            _walk_subtree(target, composite_only=False)

    for f in files:
        text = f.read_text(encoding="utf-8-sig", errors="replace")
        src_label = f.name if is_single_file else f.relative_to(target).as_posix()
        rep = audit_workflow_text(text, source_name=src_label, mode=mode)
        total_violations += rep["violation_count"]
        reports.append(rep)
    return {
        "mode": "scan",
        "rule_mode": mode,
        "files_scanned": len(files),
        "total_violations": total_violations,
        "status": "FAIL" if total_violations > 0 else "PASS",
        "reports": reports,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline security & budget gate for GitHub Actions coding-agent workflows."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic -O-safe self-tests.")
    parser.add_argument("--scan", type=str, help="Scan a workflow YAML file, workflow directory, or repository root.")
    parser.add_argument("--scan-diff", type=str, help="Scan workflow/composite-action YAML files added or modified in a unified diff patch.")
    parser.add_argument("--git-range", type=str, help="Scan workflow/composite-action YAML files in a Git revision range (requires --repo).")
    parser.add_argument("--repo", type=str, help="Optional repository root directory for --scan-diff or --git-range.")
    parser.add_argument("--replay-oss", type=str, help="Replay offline real-OSS + attack manifest JSON.")
    parser.add_argument(
        "--mode",
        type=str,
        default="calibrated",
        choices=VALID_MODES,
        help="Rule evaluation mode (default: calibrated).",
    )
    parser.add_argument("--json-out", type=str, help="Write JSON report to path.")

    args = parser.parse_args(argv)
    if not args.selftest and not args.scan and not args.scan_diff and not args.git_range and not args.replay_oss:
        parser.print_usage(sys.stderr)
        print("Error: specify --selftest, --scan <path>, --scan-diff <patch>, --git-range <range>, or --replay-oss <manifest>.", file=sys.stderr)
        return 2

    if args.selftest:
        report = run_selftest()
    elif args.replay_oss:
        manifest_path = Path(args.replay_oss)
        if not manifest_path.exists():
            print(f"Error: replay manifest does not exist: {manifest_path.name}", file=sys.stderr)
            return 2
        try:
            report = replay_oss_manifest(manifest_path)
        except (json.JSONDecodeError, ValueError) as exc:
            print(f"Error: invalid replay manifest: {exc}", file=sys.stderr)
            return 2
    elif args.git_range:
        if not args.repo:
            print("Error: --git-range requires --repo <git_worktree_dir>.", file=sys.stderr)
            return 2
        repo_dir = Path(args.repo)
        if not repo_dir.is_dir():
            print(f"Error: repo directory does not exist: {repo_dir.name}", file=sys.stderr)
            return 2
        cp = subprocess.run(
            ["git", "-C", str(repo_dir), "diff", "--unified=3", args.git_range],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if cp.returncode != 0:
            print(f"Error: git diff failed for range {args.git_range}: {cp.stderr.strip()}", file=sys.stderr)
            return 2
        report = scan_diff_workflows(cp.stdout, repo_dir=repo_dir, mode=args.mode)
    elif args.scan_diff:
        diff_path = Path(args.scan_diff)
        if not diff_path.is_file():
            print(f"Error: diff patch does not exist: {diff_path.name}", file=sys.stderr)
            return 2
        repo_dir = Path(args.repo) if args.repo else None
        if repo_dir is not None and not repo_dir.is_dir():
            print(f"Error: repo directory does not exist: {repo_dir.name}", file=sys.stderr)
            return 2
        diff_text = diff_path.read_text(encoding="utf-8-sig", errors="replace")
        report = scan_diff_workflows(diff_text, repo_dir=repo_dir, mode=args.mode)
    else:
        target = Path(args.scan)
        if not target.exists():
            print(f"Error: scan target does not exist: {target.name}", file=sys.stderr)
            return 2
        report = scan_path(target, mode=args.mode)

    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")

    print(payload, end="")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
