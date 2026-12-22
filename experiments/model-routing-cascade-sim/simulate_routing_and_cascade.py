#!/usr/bin/env python3
"""Offline simulator for coding-agent multi-model routing vs cascading.

Zero external dependencies (Python 3 stdlib only). Safe under `python -O`
(no `assert` statements in selftests or runtime validation).

Compares four execution strategies on multi-step coding traces (JSONL):
1. all_frontier             - Single warm frontier session throughout.
2. role_routing_naive       - Switches models mid-session while carrying full shared prefix
                              (exposes Prompt Cache invalidation / rebuild tax).
3. role_routing_cache_aware - Keeps warm-session stickiness when switching down costs more,
                              and isolates read-only `navigate` into a short-prefix subagent.
4. cheap_to_frontier_cascade - Always tries cheap tier first and escalates to frontier with
                              probability `escalation_prob` (computes exact break-even p*).

Also models weak-planner rework amplification when `plan` is downgraded to `cheap`.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


VALID_ROLES = ("navigate", "plan", "implement", "review")
VALID_TIERS = ("cheap", "mid", "frontier")
DEFAULT_PAIRED_MANIFEST = (
    Path(__file__).resolve().parent / "public_paired_traces" / "paired_manifest.json"
)


@dataclass(frozen=True)
class ModelTier:
    name: str
    input_per_m: float          # USD per 1M fresh input tokens
    cache_read_per_m: float     # USD per 1M cached prefix read tokens
    cache_write_per_m: float    # USD per 1M cached prefix write tokens
    output_per_m: float         # USD per 1M output tokens
    ttft_sec: float             # Time to first token (seconds)
    output_tps: float           # Output generation speed (tokens/sec)


DEFAULT_TIERS: Dict[str, ModelTier] = {
    "cheap": ModelTier(
        name="cheap",
        input_per_m=0.25,
        cache_read_per_m=0.025,
        cache_write_per_m=0.3125,
        output_per_m=1.25,
        ttft_sec=0.45,
        output_tps=140.0,
    ),
    "mid": ModelTier(
        name="mid",
        input_per_m=2.00,
        cache_read_per_m=0.20,
        cache_write_per_m=2.50,
        output_per_m=10.00,
        ttft_sec=1.10,
        output_tps=85.0,
    ),
    "frontier": ModelTier(
        name="frontier",
        input_per_m=5.00,
        cache_read_per_m=0.50,
        cache_write_per_m=6.25,
        output_per_m=25.00,
        ttft_sec=2.10,
        output_tps=55.0,
    ),
}


ROLE_DEFAULT_TIER: Dict[str, str] = {
    "navigate": "cheap",
    "plan": "frontier",
    "implement": "mid",
    "review": "frontier",
}


@dataclass(frozen=True)
class TraceStep:
    step_id: str
    role: str
    shared_prefix_tokens: int
    new_input_tokens: int
    output_tokens: int
    escalation_prob: float = 0.2
    verifier_cost_usd: float = 0.0
    verifier_latency_sec: float = 0.2
    isolated_subagent: bool = False
    subagent_prefix_tokens: int = 4000
    weak_plan_defect_prob: float = 0.0
    rework_multiplier: float = 1.0
    elapsed_since_prev_sec: float = 25.0


def _validate_non_negative_int(value: Any, field: str, line_no: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Line {line_no}: '{field}' must be a non-negative integer, got {value!r}")
    return value


def _validate_float_range(
    value: Any, field: str, line_no: int, low: float, high: Optional[float] = None
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(float(value)):
        raise ValueError(f"Line {line_no}: '{field}' must be a valid number, got {value!r}")
    fval = float(value)
    if fval < low or (high is not None and fval > high):
        bound = f"[{low}, {high}]" if high is not None else f">= {low}"
        raise ValueError(f"Line {line_no}: '{field}' must be in {bound}, got {fval}")
    return fval


_EDIT_CMD_RE = re.compile(
    r"(?:sed\s+-i|python[3]?\s+-c\s+.*(?:write_text|open\([^)]*['\"]w)|cat\s*<<|tee\s+|git\s+apply|patch\s+|>\s*[^\s&>|]+|>>\s*[^\s&>|]+|mv\s+|cp\s+|rm\s+|perl\s+-pi)",
    re.I,
)
_VERIFY_CMD_RE = re.compile(
    r"(?:\bpytest\b|\bunittest\b|node\s+--test|npm\s+test|pnpm\s+test|cargo\s+test|go\s+test|\bruff\b|\bmypy\b|\bflake8\b|\btsc\b|\beslint\b)",
    re.I,
)
_WRITE_TOOL_NAMES = frozenset(
    {
        "write_file",
        "edit_file",
        "patch_file",
        "apply_patch",
        "replace_file",
        "batch_edit",
        "edit",
        "write",
        "multiedit",
        "notebookedit",
        "file_change",
    }
)
_REVIEW_TOOL_NAMES = frozenset(
    {"run_tests", "pytest", "npm_test", "run_checks", "typecheck", "lint", "final_verify"}
)
_RECOGNIZED_TRACE_KEYS = frozenset(
    {"role", "step", "span_id", "spanId", "usage", "verified_pass", "tool_name", "tool"}
)


class PathEscapeError(ValueError):
    """Raised when a trace file or directory traverses a symlink or NTFS junction."""


def _is_link_or_junction(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
    except OSError:
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(str(path)))


def _has_link_or_junction_component(path: Path) -> bool:
    cur = Path(os.path.abspath(str(path)))
    while True:
        if _is_link_or_junction(cur):
            return True
        if cur.parent == cur:
            break
        cur = cur.parent
    return False


def _flatten_content(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        out: List[str] = []
        for item in val:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                out.append(str(item.get("text") or item.get("content") or json.dumps(item, ensure_ascii=False)))
            else:
                out.append(str(item))
        return "\n".join(out)
    if isinstance(val, dict):
        return json.dumps(val, sort_keys=True, ensure_ascii=False)
    return str(val)


def _adapt_multi_client_routing_records(records: List[Dict[str, Any]]) -> Optional[List[TraceStep]]:
    if not records:
        return None

    # 1. OpenAI Codex CLI `codex exec --json`
    if any(r.get("type") in ("thread.started", "turn.started", "item.completed", "turn.completed") for r in records):
        pending_items: List[Dict[str, Any]] = []
        turns: List[Tuple[List[Dict[str, Any]], Dict[str, Any]]] = []
        for r in records:
            rt = r.get("type")
            if rt == "item.completed" and isinstance(r.get("item"), dict):
                it = r["item"]
                if it.get("type") in ("command_execution", "file_change", "mcp_tool_call", "web_search", "agent_message"):
                    pending_items.append(it)
            elif rt == "turn.completed":
                u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
                act = [x for x in pending_items if x.get("type") != "agent_message"]
                turns.append((act or pending_items or [{"type": "agent_message"}], u))
                pending_items = []
        if pending_items:
            act = [x for x in pending_items if x.get("type") != "agent_message"]
            turns.append((act or pending_items, {}))

        steps_cx: List[TraceStep] = []
        for t_idx, (items, u) in enumerate(turns, start=1):
            raw_in = max(0, int(u.get("input_tokens") or 0))
            cr = max(0, int(u.get("cached_input_tokens") or 0))
            cw = max(0, int(u.get("cache_write_input_tokens") or 0))
            out_tok = max(len(items), int(u.get("output_tokens") or (80 * len(items))))
            shared_prefix = cr + cw
            new_in = max(0, raw_in - shared_prefix)
            if shared_prefix == 0 and raw_in > 0:
                shared_prefix = int(raw_in * 0.8)
                new_in = max(0, raw_in - shared_prefix)

            k = max(1, len(items))
            avg_pref = shared_prefix // k if k > 1 else shared_prefix
            for i_idx, it in enumerate(items, start=1):
                itype = str(it.get("type") or "")
                has_write = False
                has_verify = False
                has_err = False
                if itype == "file_change":
                    has_write = True
                elif itype == "command_execution":
                    cmd = str(it.get("command") or "")
                    ec = it.get("exit_code")
                    if ec is not None and not isinstance(ec, bool) and int(ec) != 0:
                        has_err = True
                    if cmd and _EDIT_CMD_RE.search(cmd):
                        has_write = True
                    elif cmd and _VERIFY_CMD_RE.search(cmd):
                        has_verify = True
                else:
                    tname = str(it.get("tool") or it.get("name") or "").lower()
                    if tname in _WRITE_TOOL_NAMES:
                        has_write = True
                    elif tname in _REVIEW_TOOL_NAMES:
                        has_verify = True

                if has_write:
                    role = "implement"
                elif has_verify or has_err:
                    role = "review"
                elif not steps_cx and itype == "agent_message":
                    role = "plan"
                else:
                    role = "navigate"

                if k == 1:
                    s_pref = shared_prefix
                    s_new = new_in
                    s_out = out_tok
                else:
                    ramp = 0.8 + (0.4 * (i_idx - 1) / (k - 1))
                    s_pref = max(0, int(round(avg_pref * ramp)))
                    s_new = max(10, new_in // k)
                    s_out = max(10, out_tok // k)

                steps_cx.append(
                    TraceStep(
                        step_id=f"codex_t{t_idx}_s{i_idx}" if k > 1 else f"codex_turn_{t_idx}",
                        role=role,
                        shared_prefix_tokens=s_pref,
                        new_input_tokens=s_new,
                        output_tokens=s_out,
                        escalation_prob=0.35 if has_err else 0.20,
                    )
                )
        if not steps_cx:
            raise ValueError("Codex trace contains zero executable turns")
        return steps_cx

    # 2. Claude Code `stream-json` (raw & sanitized) and project session JSONL
    is_claude = any(
        r.get("type") in ("init", "result")
        or (r.get("type") == "system" and r.get("subtype") == "init")
        or (r.get("type") == "assistant" and isinstance(r.get("message"), dict))
        or (r.get("role") in ("assistant", "user") and "shared_prefix_tokens" not in r and isinstance(r.get("content"), list))
        for r in records
    )
    if not is_claude:
        return None

    res_rec = next((r for r in reversed(records) if r.get("type") == "result"), None)
    results_by_id: Dict[str, Tuple[str, bool]] = {}
    pos_results: List[Tuple[str, bool]] = []
    for r in records:
        rt = r.get("type")
        msg = r.get("message") if isinstance(r.get("message"), dict) else r
        role = r.get("role") or msg.get("role") or (rt if rt in ("assistant", "user") else None)
        if role == "user" and isinstance(msg.get("content"), list):
            for blk in msg["content"]:
                if isinstance(blk, dict) and (blk.get("type") == "tool_result" or "tool_result" in blk):
                    raw_c = blk.get("content") if blk.get("type") == "tool_result" else blk.get("tool_result")
                    txt = _flatten_content(raw_c)
                    err = bool(blk.get("is_error"))
                    tid = blk.get("tool_use_id")
                    if isinstance(tid, str) and tid:
                        results_by_id[tid] = (txt, err)
                    pos_results.append((txt, err))

    pos_idx = 0
    turn_entries: List[Dict[str, Any]] = []
    any_turn_usage = False
    for r in records:
        rt = r.get("type")
        msg = r.get("message") if isinstance(r.get("message"), dict) else r
        role = r.get("role") or msg.get("role") or (rt if rt == "assistant" else None)
        if role != "assistant":
            continue
        u = msg.get("usage") if isinstance(msg.get("usage"), dict) else (r.get("usage") if isinstance(r.get("usage"), dict) else None)
        if isinstance(u, dict):
            any_turn_usage = True
        is_sub = bool(r.get("subagent")) or bool(r.get("parent_tool_use_id"))
        c_list = msg.get("content") if isinstance(msg.get("content"), list) else []
        tuses: List[Tuple[str, Optional[str], Dict[str, Any]]] = []
        texts: List[str] = []
        for blk in c_list:
            if not isinstance(blk, dict):
                continue
            if blk.get("type") == "tool_use":
                inp = blk.get("input") if isinstance(blk.get("input"), dict) else {}
                tuses.append((str(blk.get("name") or "tool"), str(blk["id"]) if blk.get("id") else None, inp))
            elif isinstance(blk.get("tool_use"), str):
                inp = blk.get("input") if isinstance(blk.get("input"), dict) else {}
                tuses.append((blk["tool_use"], str(blk["id"]) if blk.get("id") else None, inp))
            elif isinstance(blk.get("text"), str):
                texts.append(blk["text"])

        if not tuses and not any_turn_usage and any(x.get("has_tools") for x in turn_entries):
            continue

        has_write = False
        has_verify = False
        has_err = False
        has_plan = not tuses and not turn_entries
        char_weight = sum(len(t) for t in texts) + 40
        for tname, tid, inp in tuses:
            if tid and tid in results_by_id:
                tr_txt, tr_err = results_by_id[tid]
            elif pos_idx < len(pos_results):
                tr_txt, tr_err = pos_results[pos_idx]
            else:
                tr_txt, tr_err = ("", False)
            pos_idx += 1
            char_weight += len(json.dumps(inp, ensure_ascii=False)) + len(tr_txt)
            tl = tname.lower()
            cmd = str(inp.get("command") or "")
            ec_m = re.search(r"Exit code:?\s*(-?\d+)", tr_txt)
            ec = int(ec_m.group(1)) if ec_m else 0
            if tr_err or ec != 0:
                has_err = True
            if tl in _WRITE_TOOL_NAMES or (cmd and _EDIT_CMD_RE.search(cmd)):
                has_write = True
            elif tl in _REVIEW_TOOL_NAMES or (cmd and _VERIFY_CMD_RE.search(cmd)):
                has_verify = True
            elif tl in ("todowrite", "enterplanmode", "plan"):
                has_plan = True

        if has_write:
            step_role = "implement"
        elif has_verify or has_err:
            step_role = "review"
        elif has_plan:
            step_role = "plan"
        else:
            step_role = "navigate"
        if is_sub and step_role not in ("implement", "review"):
            step_role = "navigate"

        turn_entries.append({
            "role": step_role,
            "is_sub": is_sub,
            "has_err": has_err,
            "has_tools": bool(tuses),
            "usage": u,
            "weight": max(40, char_weight),
        })

    if not any_turn_usage and any(x["has_tools"] for x in turn_entries):
        turn_entries = [x for x in turn_entries if x["has_tools"]]
    if not turn_entries:
        raise ValueError("Claude stream trace contains zero assistant steps")

    res_u = res_rec.get("usage") if isinstance(res_rec, dict) and isinstance(res_rec.get("usage"), dict) else {}
    agg_prefix = max(0, int(res_u.get("cache_creation_input_tokens") or 0) + int(res_u.get("cache_read_input_tokens") or 0))
    agg_fresh = max(0, int(res_u.get("input_tokens") or 0))
    agg_out = max(len(turn_entries), int(res_u.get("output_tokens") or (len(turn_entries) * 120)))
    n_turns = len(turn_entries)
    sum_w = sum(x["weight"] for x in turn_entries) or 1

    steps_cc: List[TraceStep] = []
    for idx_t, te in enumerate(turn_entries, start=1):
        u = te["usage"]
        if any_turn_usage and isinstance(u, dict):
            cw = max(0, int(u.get("cache_creation_input_tokens") or 0))
            cr = max(0, int(u.get("cache_read_input_tokens") or 0))
            u_in = max(0, int(u.get("input_tokens") or 0))
            u_out = max(1, int(u.get("output_tokens") or 80))
            shared_p = cw + cr
            new_i = u_in
        else:
            avg_p = agg_prefix // n_turns if agg_prefix > 0 else 4000
            ramp = 0.75 + (0.5 * (idx_t - 1) / max(1, n_turns - 1)) if n_turns > 1 else 1.0
            shared_p = max(0, int(round(avg_p * ramp)))
            new_i = max(10, int(round(agg_fresh * (te["weight"] / sum_w))) if agg_fresh > 0 else (te["weight"] // 8))
            u_out = max(20, int(round(agg_out * (te["weight"] / sum_w))))

        sub_pref = min(max(1000, shared_p // 3 or 3000), 8000) if te["is_sub"] else 4000
        steps_cc.append(
            TraceStep(
                step_id=f"claude_turn_{idx_t}",
                role=te["role"],
                shared_prefix_tokens=shared_p,
                new_input_tokens=new_i,
                output_tokens=u_out,
                escalation_prob=0.35 if te["has_err"] else 0.20,
                isolated_subagent=bool(te["is_sub"]),
                subagent_prefix_tokens=sub_pref,
            )
        )
    return steps_cc


def _adapt_mini_swe_traj_to_steps(doc: Dict[str, Any]) -> List[TraceStep]:
    msgs = doc.get("messages")
    if not isinstance(msgs, list) or not msgs:
        raise ValueError("Invalid mini-swe-agent trajectory: expected non-empty 'messages' list")
    steps: List[TraceStep] = []
    prev_cum_tokens = 0
    cum_chars = 0
    i = 0
    while i < len(msgs):
        m = msgs[i]
        if not isinstance(m, dict):
            i += 1
            continue
        content = m.get("content") or ""
        if isinstance(content, list):
            content = " ".join(str(x) for x in content)
        cum_chars += len(str(content))
        if m.get("role") == "assistant":
            tcs = m.get("tool_calls") or []
            j = i + 1
            while j < len(msgs) and isinstance(msgs[j], dict) and msgs[j].get("role") == "tool":
                rc = msgs[j].get("content") or ""
                if isinstance(rc, list):
                    rc = " ".join(str(x) for x in rc)
                cum_chars += len(str(rc))
                j += 1
            cmds: List[str] = []
            for tc in tcs:
                if isinstance(tc, dict):
                    raw_args = tc.get("arguments") or {}
                    if isinstance(raw_args, str):
                        try:
                            raw_args = json.loads(raw_args)
                        except json.JSONDecodeError:
                            raw_args = {"command": raw_args}
                    if isinstance(raw_args, dict) and raw_args.get("command"):
                        cmds.append(str(raw_args["command"]))
            cmd_str = " && ".join(cmds).strip()
            if not tcs and not steps:
                role = "plan"
            elif cmd_str and _EDIT_CMD_RE.search(cmd_str):
                role = "implement"
            elif cmd_str and _VERIFY_CMD_RE.search(cmd_str):
                role = "review"
            else:
                role = "navigate"
            total_in = max(500, cum_chars // 4)
            out_tok = max(50, (len(str(content)) + len(cmd_str)) // 4)
            if not steps:
                shared_prefix = int(total_in * 0.8)
                new_in = max(0, total_in - shared_prefix)
            else:
                shared_prefix = min(prev_cum_tokens, total_in)
                new_in = max(0, total_in - shared_prefix)
            prev_cum_tokens = total_in
            steps.append(
                TraceStep(
                    step_id=f"traj_step_{len(steps) + 1}",
                    role=role,
                    shared_prefix_tokens=shared_prefix,
                    new_input_tokens=new_in,
                    output_tokens=out_tok,
                )
            )
            i = j
        else:
            i += 1
    if not steps:
        raise ValueError("Invalid mini-swe-agent trajectory: zero assistant steps")
    return steps


def _filter_otel_container_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if len(records) <= 1:
        return records
    parent_ids = {
        str(r.get("parent_span_id") or r.get("parentSpanId") or r.get("parent_id"))
        for r in records
        if (r.get("parent_span_id") or r.get("parentSpanId") or r.get("parent_id"))
    }
    if not parent_ids:
        return records
    filtered: List[Dict[str, Any]] = []
    for r in records:
        sid = str(r.get("span_id") or r.get("spanId") or "")
        attrs = r.get("attributes") if isinstance(r.get("attributes"), dict) else {}
        op = str(attrs.get("gen_ai.operation.name") or r.get("gen_ai.operation.name") or "").lower()
        is_container = (
            sid in parent_ids
            and (r.get("kind") == "session" or op == "invoke_agent" or r.get("name") in ("agent.run", "session"))
            and "usage" not in r
            and "tool_name" not in r
            and "tool" not in r
        )
        if not is_container:
            filtered.append(r)
    return filtered or records


def _infer_role_from_external_record(obj: Dict[str, Any], step_index: int) -> str:
    attrs = obj.get("attributes") if isinstance(obj.get("attributes"), dict) else {}
    tool_name = str(
        obj.get("tool_name")
        or attrs.get("gen_ai.tool.name")
        or obj.get("tool")
        or obj.get("name")
        or ""
    ).strip().lower()
    raw_args = obj.get("arguments", obj.get("args", attrs.get("gen_ai.tool.call.arguments", {})))
    if isinstance(raw_args, str):
        try:
            parsed = json.loads(raw_args)
            args_dict = parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            args_dict = {"command": raw_args}
    elif isinstance(raw_args, dict):
        args_dict = raw_args
    else:
        args_dict = {}
    cmd_str = str(args_dict.get("command") or "")

    files_changed = obj.get("files_changed", 0)
    if isinstance(files_changed, int) and not isinstance(files_changed, bool) and files_changed > 0:
        return "implement"
    if tool_name in _WRITE_TOOL_NAMES or bool(obj.get("new_state_hash")) or (cmd_str and _EDIT_CMD_RE.search(cmd_str)):
        return "implement"
    if tool_name in _REVIEW_TOOL_NAMES or (cmd_str and _VERIFY_CMD_RE.search(cmd_str)) or "verified_pass" in obj:
        return "review"
    if tool_name in ("monologue", "plan", "planner", "architect"):
        return "plan" if step_index == 1 else "review"
    if str(obj.get("tool_status", "")).lower() == "error":
        return "review"
    return "navigate"


def parse_trace_jsonl(path: Path) -> List[TraceStep]:
    if _has_link_or_junction_component(path):
        raise PathEscapeError(f"Trace path traverses symlink or NTFS junction: {path}")
    if not path.exists():
        raise FileNotFoundError(f"Trace file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Trace path is not a file: {path}")

    raw_text = path.read_text(encoding="utf-8-sig")
    stripped_doc = raw_text.strip()
    if not stripped_doc:
        raise ValueError(f"Trace file contains no valid steps: {path}")

    raw_records: Optional[List[Tuple[int, Dict[str, Any]]]] = None
    if stripped_doc.startswith("{") or stripped_doc.startswith("["):
        try:
            doc = json.loads(stripped_doc)
        except json.JSONDecodeError:
            doc = None
        if doc is not None:
            if isinstance(doc, dict) and isinstance(doc.get("messages"), list) and "role" not in doc:
                return _adapt_mini_swe_traj_to_steps(doc)
            if isinstance(doc, list):
                if not all(isinstance(x, dict) for x in doc):
                    raise ValueError("JSON trace array must contain only objects")
                filtered = _filter_otel_container_records(list(doc))
                raw_records = [(idx, rec) for idx, rec in enumerate(filtered, start=1)]
            elif isinstance(doc, dict):
                if isinstance(doc.get("spans"), list):
                    filtered = _filter_otel_container_records([s for s in doc["spans"] if isinstance(s, dict)])
                    raw_records = [(idx, rec) for idx, rec in enumerate(filtered, start=1)]
                elif isinstance(doc.get("minimal_spans"), list):
                    filtered = _filter_otel_container_records([s for s in doc["minimal_spans"] if isinstance(s, dict)])
                    raw_records = [(idx, rec) for idx, rec in enumerate(filtered, start=1)]
                elif isinstance(doc.get("resourceSpans"), list):
                    flat: List[Dict[str, Any]] = []
                    for rs in doc["resourceSpans"]:
                        if isinstance(rs, dict):
                            for ss in rs.get("scopeSpans", []):
                                if isinstance(ss, dict):
                                    for sp in ss.get("spans", []):
                                        if isinstance(sp, dict):
                                            flat.append(sp)
                    filtered = _filter_otel_container_records(flat)
                    raw_records = [(idx, rec) for idx, rec in enumerate(filtered, start=1)]
                else:
                    raw_records = [(1, doc)]
            else:
                raise ValueError("Trace root must be a JSON object or array")

    if raw_records is None:
        parsed_lines: List[Tuple[int, Dict[str, Any]]] = []
        for idx, raw_line in enumerate(raw_text.splitlines(), start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Line {idx}: malformed JSON ({exc.msg})") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"Line {idx}: JSONL entry must be an object")
            parsed_lines.append((idx, obj))
        if parsed_lines:
            only_objs = [o for _, o in parsed_lines]
            filtered_objs = _filter_otel_container_records(only_objs)
            if len(filtered_objs) != len(only_objs):
                raw_records = [(idx, rec) for idx, rec in enumerate(filtered_objs, start=1)]
            else:
                raw_records = parsed_lines
        else:
            raw_records = []

    if raw_records:
        mc_steps = _adapt_multi_client_routing_records([rec for _, rec in raw_records])
        if mc_steps is not None:
            return mc_steps

    steps: List[TraceStep] = []
    prev_total_in = 0
    for step_seq, (idx, obj) in enumerate(raw_records, start=1):
        if not any(k in obj for k in _RECOGNIZED_TRACE_KEYS):
            raise ValueError(f"Line {idx}: unrecognized trace record schema")

        raw_step_id = obj.get("step_id", obj.get("span_id", obj.get("spanId", obj.get("task_id"))))
        if raw_step_id is None and "step" in obj:
            raw_step_id = f"step_{obj['step']}"
        step_id = str(raw_step_id if raw_step_id is not None else f"step_{idx}").strip()
        if not step_id:
            raise ValueError(f"Line {idx}: 'step_id' must be non-empty")

        if "role" in obj:
            role = obj.get("role")
            if role not in VALID_ROLES:
                raise ValueError(f"Line {idx}: 'role' must be one of {VALID_ROLES}, got {role!r}")
            shared_prefix = _validate_non_negative_int(
                obj.get("shared_prefix_tokens", 0), "shared_prefix_tokens", idx
            )
            new_input = _validate_non_negative_int(
                obj.get("new_input_tokens", 0), "new_input_tokens", idx
            )
            output_tokens = _validate_non_negative_int(
                obj.get("output_tokens", 0), "output_tokens", idx
            )
        else:
            role = _infer_role_from_external_record(obj, step_seq)
            usage = obj.get("usage") if isinstance(obj.get("usage"), dict) else {}
            attrs = obj.get("attributes") if isinstance(obj.get("attributes"), dict) else {}
            if "shared_prefix_tokens" in obj or "new_input_tokens" in obj:
                shared_prefix = _validate_non_negative_int(
                    obj.get("shared_prefix_tokens", 0), "shared_prefix_tokens", idx
                )
                new_input = _validate_non_negative_int(
                    obj.get("new_input_tokens", 0), "new_input_tokens", idx
                )
            elif (
                "cache_read_tokens" in obj
                or "cache_write_tokens" in obj
                or "cache_read_tokens" in usage
                or "cache_write_tokens" in usage
                or "cache_read_input_tokens" in usage
                or "cache_creation_input_tokens" in usage
                or "cached_tokens" in usage
                or "cachedContentTokenCount" in usage
            ):
                cw = _validate_non_negative_int(
                    obj.get("cache_write_tokens", usage.get("cache_write_tokens", usage.get("cache_creation_input_tokens", 0))) or 0,
                    "cache_write_tokens",
                    idx,
                )
                cr = _validate_non_negative_int(
                    obj.get("cache_read_tokens", usage.get("cache_read_tokens", usage.get("cache_read_input_tokens", usage.get("cachedContentTokenCount", 0)))) or 0,
                    "cache_read_tokens",
                    idx,
                )
                raw_in = _validate_non_negative_int(
                    obj.get("input_tokens", usage.get("input_tokens", usage.get("prompt_tokens", usage.get("promptTokenCount", 0)))) or 0,
                    "input_tokens",
                    idx,
                )
                shared_prefix = cw + cr
                if "prompt_tokens" in usage or "promptTokenCount" in usage or "verified_pass" in obj:
                    new_input = max(0, raw_in - shared_prefix)
                else:
                    new_input = raw_in
                prev_total_in = shared_prefix + new_input
            else:
                total_in = _validate_non_negative_int(
                    obj.get("input_tokens", usage.get("input_tokens", usage.get("prompt_tokens", usage.get("promptTokenCount", attrs.get("gen_ai.usage.input_tokens", 0))))) or 0,
                    "input_tokens",
                    idx,
                )
                if step_seq == 1:
                    shared_prefix = int(total_in * 0.8)
                    new_input = max(0, total_in - shared_prefix)
                else:
                    shared_prefix = min(prev_total_in, total_in)
                    new_input = max(0, total_in - shared_prefix)
                prev_total_in = total_in
            output_tokens = _validate_non_negative_int(
                obj.get(
                    "output_tokens",
                    usage.get(
                        "output_tokens",
                        usage.get("completion_tokens", usage.get("candidatesTokenCount", attrs.get("gen_ai.usage.output_tokens", 120))),
                    ),
                )
                or 0,
                "output_tokens",
                idx,
            )

        default_esc = 0.35 if (str(obj.get("tool_status", "")).lower() == "error" or obj.get("verified_pass") is False) else 0.2
        esc_prob = _validate_float_range(
            obj.get("escalation_prob", default_esc), "escalation_prob", idx, 0.0, 1.0
        )
        ver_cost = _validate_float_range(
            obj.get("verifier_cost_usd", 0.0), "verifier_cost_usd", idx, 0.0, None
        )
        ver_lat = _validate_float_range(
            obj.get("verifier_latency_sec", 0.2), "verifier_latency_sec", idx, 0.0, None
        )
        isolated = obj.get("isolated_subagent", False)
        if not isinstance(isolated, bool):
            raise ValueError(f"Line {idx}: 'isolated_subagent' must be a boolean")
        sub_prefix = _validate_non_negative_int(
            obj.get("subagent_prefix_tokens", 4000), "subagent_prefix_tokens", idx
        )
        weak_prob = _validate_float_range(
            obj.get("weak_plan_defect_prob", 0.0), "weak_plan_defect_prob", idx, 0.0, 1.0
        )
        rework_mult = _validate_float_range(
            obj.get("rework_multiplier", 1.0), "rework_multiplier", idx, 0.0, None
        )
        elapsed = _validate_float_range(
            obj.get("elapsed_since_prev_sec", 25.0), "elapsed_since_prev_sec", idx, 0.0, None
        )

        steps.append(
            TraceStep(
                step_id=step_id,
                role=role,
                shared_prefix_tokens=shared_prefix,
                new_input_tokens=new_input,
                output_tokens=output_tokens,
                escalation_prob=esc_prob,
                verifier_cost_usd=ver_cost,
                verifier_latency_sec=ver_lat,
                isolated_subagent=isolated,
                subagent_prefix_tokens=sub_prefix,
                weak_plan_defect_prob=weak_prob,
                rework_multiplier=rework_mult,
                elapsed_since_prev_sec=elapsed,
            )
        )

    if not steps:
        raise ValueError(f"Trace file contains no valid steps: {path}")
    return steps


def call_cost_and_latency(
    tier: ModelTier,
    prefix_tokens: int,
    new_input_tokens: int,
    output_tokens: int,
    cache_warm: bool,
) -> Tuple[float, float, float]:
    """Return (total_cost_usd, latency_sec, cache_miss_penalty_usd)."""
    m = 1_000_000.0
    if prefix_tokens <= 0:
        prefix_cost = 0.0
        penalty = 0.0
    elif cache_warm:
        prefix_cost = (prefix_tokens / m) * tier.cache_read_per_m
        penalty = 0.0
    else:
        prefix_cost = (prefix_tokens / m) * tier.cache_write_per_m
        warm_equiv = (prefix_tokens / m) * tier.cache_read_per_m
        penalty = max(0.0, prefix_cost - warm_equiv)

    new_in_cost = (new_input_tokens / m) * tier.input_per_m
    out_cost = (output_tokens / m) * tier.output_per_m
    total_cost = prefix_cost + new_in_cost + out_cost
    latency = tier.ttft_sec + (output_tokens / tier.output_tps if tier.output_tps > 0 else 0.0)
    return total_cost, latency, penalty


def compute_cascade_breakeven(
    c_frontier_direct: float,
    c_cheap_attempt: float,
    c_verifier: float,
    c_frontier_escalation: float,
) -> float:
    """Return exact break-even escalation rate p* where E[C_cascade] == C_frontier.

    Note: p* can be <= 0 when the cheap attempt + verifier alone exceeds a warm
    frontier call, or > 1.0 only if cheap + escalation somehow costs less (not
    possible in standard pricing). Caller interprets p < p* as cascade-favorable.
    """
    if c_frontier_escalation <= 0.0:
        return 0.0
    return (c_frontier_direct - c_cheap_attempt - c_verifier) / c_frontier_escalation


def simulate_all_frontier(
    steps: List[TraceStep],
    tiers: Dict[str, ModelTier] = DEFAULT_TIERS,
    cache_ttl_sec: float = 300.0,
) -> Dict[str, Any]:
    tier = tiers["frontier"]
    total_cost = 0.0
    total_latency = 0.0
    total_cache_penalty = 0.0
    cache_hits = 0
    cache_misses = 0
    warm = False
    per_step: List[Dict[str, Any]] = []

    for i, step in enumerate(steps):
        if i > 0 and step.elapsed_since_prev_sec > cache_ttl_sec:
            warm = False
        is_hit = warm and step.shared_prefix_tokens > 0
        cost, lat, penalty = call_cost_and_latency(
            tier, step.shared_prefix_tokens, step.new_input_tokens, step.output_tokens, is_hit
        )
        if step.shared_prefix_tokens > 0:
            if is_hit:
                cache_hits += 1
            else:
                cache_misses += 1
            warm = True
        total_cost += cost
        total_latency += lat
        total_cache_penalty += penalty
        per_step.append(
            {
                "step_id": step.step_id,
                "role": step.role,
                "tier": "frontier",
                "cache_warm": is_hit,
                "cost_usd": round(cost, 6),
                "latency_sec": round(lat, 3),
                "cache_penalty_usd": round(penalty, 6),
            }
        )

    return {
        "strategy": "all_frontier",
        "total_cost_usd": round(total_cost, 6),
        "total_latency_sec": round(total_latency, 3),
        "cache_miss_penalty_usd": round(total_cache_penalty, 6),
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "steps": per_step,
    }


def simulate_role_routing_naive(
    steps: List[TraceStep],
    tiers: Dict[str, ModelTier] = DEFAULT_TIERS,
    cache_ttl_sec: float = 300.0,
) -> Dict[str, Any]:
    """Mid-session model switching carrying the full conversation prefix.

    Every switch to a different model starts cold on that model and invalidates
    the previous model's prefix continuity (next turn back must rebuild cache).
    """
    total_cost = 0.0
    total_latency = 0.0
    total_cache_penalty = 0.0
    cache_hits = 0
    cache_misses = 0
    switches = 0
    prev_tier_name: Optional[str] = None
    per_step: List[Dict[str, Any]] = []

    for i, step in enumerate(steps):
        target_name = ROLE_DEFAULT_TIER[step.role]
        tier = tiers[target_name]
        switched = prev_tier_name is not None and target_name != prev_tier_name
        if switched:
            switches += 1
        ttl_ok = i == 0 or step.elapsed_since_prev_sec <= cache_ttl_sec
        is_hit = (
            prev_tier_name == target_name
            and ttl_ok
            and step.shared_prefix_tokens > 0
        )
        cost, lat, penalty = call_cost_and_latency(
            tier, step.shared_prefix_tokens, step.new_input_tokens, step.output_tokens, is_hit
        )
        if step.shared_prefix_tokens > 0:
            if is_hit:
                cache_hits += 1
            else:
                cache_misses += 1
        prev_tier_name = target_name
        total_cost += cost
        total_latency += lat
        total_cache_penalty += penalty
        per_step.append(
            {
                "step_id": step.step_id,
                "role": step.role,
                "tier": target_name,
                "switched": switched,
                "cache_warm": is_hit,
                "cost_usd": round(cost, 6),
                "latency_sec": round(lat, 3),
                "cache_penalty_usd": round(penalty, 6),
            }
        )

    return {
        "strategy": "role_routing_naive",
        "total_cost_usd": round(total_cost, 6),
        "total_latency_sec": round(total_latency, 3),
        "cache_miss_penalty_usd": round(total_cache_penalty, 6),
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "model_switches": switches,
        "steps": per_step,
    }


def simulate_role_routing_cache_aware(
    steps: List[TraceStep],
    tiers: Dict[str, ModelTier] = DEFAULT_TIERS,
    cache_ttl_sec: float = 300.0,
) -> Dict[str, Any]:
    """Cache-aware role routing (OpenChamber-style stickiness + isolated read-only subagent).

    Rules:
    - If `role == 'navigate'` and `isolated_subagent` is True, dispatch to a fresh
      short-prefix `cheap` subagent (`subagent_prefix_tokens`) WITHOUT evicting
      the parent session's warm model cache.
    - Otherwise, if the parent session already has a warm cache on a higher tier
      (within TTL) and switching down to `target_tier` would cost more than staying
      warm on the current tier (or trigger a rebuild on the very next turn), stay
      on the warm parent tier ("Try to preserve cache usage").
    """
    total_cost = 0.0
    total_latency = 0.0
    total_cache_penalty = 0.0
    cache_hits = 0
    cache_misses = 0
    stickiness_overrides = 0
    isolated_dispatches = 0
    parent_tier_name: Optional[str] = None
    parent_elapsed_accum = 0.0
    per_step: List[Dict[str, Any]] = []

    for i, step in enumerate(steps):
        if i > 0:
            parent_elapsed_accum += step.elapsed_since_prev_sec
        else:
            parent_elapsed_accum = 0.0

        target_name = ROLE_DEFAULT_TIER[step.role]

        if step.role == "navigate" and step.isolated_subagent:
            isolated_dispatches += 1
            tier = tiers["cheap"]
            # Isolated subagent starts fresh on a small prefix; parent cache stays warm.
            cost, lat, penalty = call_cost_and_latency(
                tier, step.subagent_prefix_tokens, step.new_input_tokens, step.output_tokens, False
            )
            parent_elapsed_accum += lat
            cache_misses += 1 if step.subagent_prefix_tokens > 0 else 0
            total_cost += cost
            total_latency += lat
            total_cache_penalty += penalty
            per_step.append(
                {
                    "step_id": step.step_id,
                    "role": step.role,
                    "tier": "cheap",
                    "mode": "isolated_subagent",
                    "cache_warm": False,
                    "cost_usd": round(cost, 6),
                    "latency_sec": round(lat, 3),
                    "cache_penalty_usd": round(penalty, 6),
                }
            )
            continue

        parent_warm = (
            parent_tier_name is not None
            and parent_elapsed_accum <= cache_ttl_sec
            and step.shared_prefix_tokens > 0
        )

        chosen_name = target_name
        mode = "routed"
        if parent_warm and parent_tier_name is not None and target_name != parent_tier_name:
            # Compare staying warm on parent vs cold switch to target
            stay_cost, _, _ = call_cost_and_latency(
                tiers[parent_tier_name],
                step.shared_prefix_tokens,
                step.new_input_tokens,
                step.output_tokens,
                True,
            )
            switch_cost, _, _ = call_cost_and_latency(
                tiers[target_name],
                step.shared_prefix_tokens,
                step.new_input_tokens,
                step.output_tokens,
                False,
            )
            # Only stick when downgrading or equal-tiering; never block an upgrade to frontier.
            tier_rank = {"cheap": 0, "mid": 1, "frontier": 2}
            if tier_rank[target_name] < tier_rank[parent_tier_name] and stay_cost <= switch_cost:
                chosen_name = parent_tier_name
                mode = "cache_sticky_hold"
                stickiness_overrides += 1

        is_hit = parent_warm and chosen_name == parent_tier_name
        cost, lat, penalty = call_cost_and_latency(
            tiers[chosen_name],
            step.shared_prefix_tokens,
            step.new_input_tokens,
            step.output_tokens,
            is_hit,
        )
        if step.shared_prefix_tokens > 0:
            if is_hit:
                cache_hits += 1
            else:
                cache_misses += 1
        parent_tier_name = chosen_name
        parent_elapsed_accum = 0.0
        total_cost += cost
        total_latency += lat
        total_cache_penalty += penalty
        per_step.append(
            {
                "step_id": step.step_id,
                "role": step.role,
                "tier": chosen_name,
                "mode": mode,
                "cache_warm": is_hit,
                "cost_usd": round(cost, 6),
                "latency_sec": round(lat, 3),
                "cache_penalty_usd": round(penalty, 6),
            }
        )

    return {
        "strategy": "role_routing_cache_aware",
        "total_cost_usd": round(total_cost, 6),
        "total_latency_sec": round(total_latency, 3),
        "cache_miss_penalty_usd": round(total_cache_penalty, 6),
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "stickiness_overrides": stickiness_overrides,
        "isolated_dispatches": isolated_dispatches,
        "steps": per_step,
    }


def simulate_cheap_to_frontier_cascade(
    steps: List[TraceStep],
    tiers: Dict[str, ModelTier] = DEFAULT_TIERS,
    cache_ttl_sec: float = 300.0,
) -> Dict[str, Any]:
    """Cheap-first cascading with escalation to frontier when cheap fails check.

    Computes exact per-step and aggregate break-even escalation rate p*.
    Models the fact that if an escalated step lands on a cold frontier prefix
    (because the cheap attempt ran in between or frontier was not warm), escalation
    pays the cold frontier write cost.
    """
    cheap = tiers["cheap"]
    frontier = tiers["frontier"]

    total_expected_cost = 0.0
    total_expected_latency = 0.0
    total_frontier_direct = 0.0
    total_cheap_base = 0.0
    total_verifier = 0.0
    total_esc_frontier_cost = 0.0
    over_breakeven_steps = 0

    cheap_warm = False
    frontier_direct_warm = False
    per_step: List[Dict[str, Any]] = []

    for i, step in enumerate(steps):
        if i > 0 and step.elapsed_since_prev_sec > cache_ttl_sec:
            cheap_warm = False
            frontier_direct_warm = False

        # Direct all-frontier reference for this step
        f_direct_hit = frontier_direct_warm and step.shared_prefix_tokens > 0
        c_f_direct, _, _ = call_cost_and_latency(
            frontier,
            step.shared_prefix_tokens,
            step.new_input_tokens,
            step.output_tokens,
            f_direct_hit,
        )
        if step.shared_prefix_tokens > 0:
            frontier_direct_warm = True

        # Cheap attempt in cascade
        c_hit = cheap_warm and step.shared_prefix_tokens > 0
        c_cheap, l_cheap, _ = call_cost_and_latency(
            cheap,
            step.shared_prefix_tokens,
            step.new_input_tokens,
            step.output_tokens,
            c_hit,
        )
        if step.shared_prefix_tokens > 0:
            cheap_warm = True

        # Escalated frontier call starts cold (no warm frontier cache maintained by cheap path)
        c_f_esc, l_f_esc, _ = call_cost_and_latency(
            frontier,
            step.shared_prefix_tokens,
            step.new_input_tokens,
            step.output_tokens,
            False,
        )

        p = step.escalation_prob
        exp_cost = c_cheap + step.verifier_cost_usd + p * c_f_esc
        exp_lat = l_cheap + step.verifier_latency_sec + p * l_f_esc
        p_star = compute_cascade_breakeven(c_f_direct, c_cheap, step.verifier_cost_usd, c_f_esc)
        over = p > p_star
        if over:
            over_breakeven_steps += 1

        total_expected_cost += exp_cost
        total_expected_latency += exp_lat
        total_frontier_direct += c_f_direct
        total_cheap_base += c_cheap
        total_verifier += step.verifier_cost_usd
        total_esc_frontier_cost += c_f_esc

        per_step.append(
            {
                "step_id": step.step_id,
                "role": step.role,
                "escalation_prob": round(p, 4),
                "breakeven_p_star": round(p_star, 4),
                "over_breakeven": over,
                "expected_cost_usd": round(exp_cost, 6),
                "direct_frontier_cost_usd": round(c_f_direct, 6),
                "expected_latency_sec": round(exp_lat, 3),
            }
        )

    agg_p_star = compute_cascade_breakeven(
        total_frontier_direct, total_cheap_base, total_verifier, total_esc_frontier_cost
    )
    weighted_p = (
        sum(s.escalation_prob for s in steps) / len(steps) if steps else 0.0
    )

    return {
        "strategy": "cheap_to_frontier_cascade",
        "total_cost_usd": round(total_expected_cost, 6),
        "total_latency_sec": round(total_expected_latency, 3),
        "aggregate_breakeven_p_star": round(agg_p_star, 4),
        "mean_escalation_prob": round(weighted_p, 4),
        "over_breakeven_steps": over_breakeven_steps,
        "steps": per_step,
    }


def simulate_weak_planner_rework(
    steps: List[TraceStep],
    tiers: Dict[str, ModelTier] = DEFAULT_TIERS,
) -> Dict[str, Any]:
    """Quantify rework amplification when `plan` steps are downgraded to `cheap`."""
    plan_steps = [s for s in steps if s.role == "plan"]
    downstream_steps = [s for s in steps if s.role in ("implement", "review")]
    if not plan_steps:
        return {
            "applicable": False,
            "plan_savings_usd": 0.0,
            "expected_rework_cost_usd": 0.0,
            "net_delta_usd": 0.0,
            "verdict": "NO_PLAN_STEP",
        }

    plan_frontier_cost = 0.0
    plan_cheap_cost = 0.0
    for s in plan_steps:
        cf, _, _ = call_cost_and_latency(
            tiers["frontier"], s.shared_prefix_tokens, s.new_input_tokens, s.output_tokens, False
        )
        cc, _, _ = call_cost_and_latency(
            tiers["cheap"], s.shared_prefix_tokens, s.new_input_tokens, s.output_tokens, False
        )
        plan_frontier_cost += cf
        plan_cheap_cost += cc

    downstream_cost = 0.0
    for s in downstream_steps:
        tier_name = ROLE_DEFAULT_TIER[s.role]
        cd, _, _ = call_cost_and_latency(
            tiers[tier_name], s.shared_prefix_tokens, s.new_input_tokens, s.output_tokens, False
        )
        downstream_cost += cd

    max_defect_prob = max(s.weak_plan_defect_prob for s in plan_steps)
    max_rework_mult = max(s.rework_multiplier for s in plan_steps)
    plan_savings = plan_frontier_cost - plan_cheap_cost
    expected_rework = max_defect_prob * max_rework_mult * downstream_cost
    net_delta = expected_rework - plan_savings  # > 0 means downgrading planner lost money

    return {
        "applicable": True,
        "plan_frontier_cost_usd": round(plan_frontier_cost, 6),
        "plan_cheap_cost_usd": round(plan_cheap_cost, 6),
        "plan_savings_usd": round(plan_savings, 6),
        "downstream_cost_usd": round(downstream_cost, 6),
        "weak_plan_defect_prob": round(max_defect_prob, 4),
        "rework_multiplier": round(max_rework_mult, 2),
        "expected_rework_cost_usd": round(expected_rework, 6),
        "net_delta_usd": round(net_delta, 6),
        "verdict": "REWORK_AMPLIFICATION_LOSS" if net_delta > 0 else "NET_SAVING",
    }


def evaluate_trace(
    steps: List[TraceStep],
    tiers: Dict[str, ModelTier] = DEFAULT_TIERS,
    cache_ttl_sec: float = 300.0,
) -> Dict[str, Any]:
    s_frontier = simulate_all_frontier(steps, tiers, cache_ttl_sec)
    s_naive = simulate_role_routing_naive(steps, tiers, cache_ttl_sec)
    s_aware = simulate_role_routing_cache_aware(steps, tiers, cache_ttl_sec)
    s_cascade = simulate_cheap_to_frontier_cascade(steps, tiers, cache_ttl_sec)
    rework = simulate_weak_planner_rework(steps, tiers)

    strategies = [s_frontier, s_naive, s_aware, s_cascade]
    cheapest = min(strategies, key=lambda x: x["total_cost_usd"])
    fastest = min(strategies, key=lambda x: x["total_latency_sec"])

    f_cost = s_frontier["total_cost_usd"]
    savings_pct = {}
    for s in strategies:
        if f_cost > 0:
            pct = ((f_cost - s["total_cost_usd"]) / f_cost) * 100.0
        else:
            pct = 0.0
        savings_pct[s["strategy"]] = round(pct, 2)

    return {
        "step_count": len(steps),
        "role_distribution": {r: sum(1 for s in steps if s.role == r) for r in VALID_ROLES},
        "cache_ttl_sec": cache_ttl_sec,
        "strategies": {
            "all_frontier": s_frontier,
            "role_routing_naive": s_naive,
            "role_routing_cache_aware": s_aware,
            "cheap_to_frontier_cascade": s_cascade,
        },
        "savings_vs_all_frontier_pct": savings_pct,
        "cheapest_strategy": cheapest["strategy"],
        "fastest_strategy": fastest["strategy"],
        "weak_planner_rework": rework,
    }


def build_synthetic_scenarios() -> Dict[str, List[TraceStep]]:
    return {
        "1_healthy_isolated_role_routing": [
            TraceStep("nav1", "navigate", 15000, 1500, 800, escalation_prob=0.05, isolated_subagent=True, subagent_prefix_tokens=3000),
            TraceStep("nav2", "navigate", 15000, 1800, 900, escalation_prob=0.05, isolated_subagent=True, subagent_prefix_tokens=3000),
            TraceStep("nav3", "navigate", 15000, 1600, 800, escalation_prob=0.05, isolated_subagent=True, subagent_prefix_tokens=3000),
            TraceStep("plan1", "plan", 12000, 2500, 1400, escalation_prob=0.80, weak_plan_defect_prob=0.30, rework_multiplier=1.2),
            TraceStep("impl1", "implement", 16000, 3000, 4200, escalation_prob=0.25),
            TraceStep("impl2", "implement", 20000, 2800, 4500, escalation_prob=0.20),
            TraceStep("impl3", "implement", 24000, 2600, 4000, escalation_prob=0.20),
            TraceStep("impl4", "implement", 28000, 2200, 3800, escalation_prob=0.15),
            TraceStep("rev1", "review", 18000, 2000, 1200, escalation_prob=0.65),
        ],
        "2_mid_session_cache_thrash": [
            TraceStep("plan1", "plan", 120000, 2500, 1200, escalation_prob=0.75),
            TraceStep("nav1", "navigate", 122000, 1200, 400, escalation_prob=0.10, isolated_subagent=False),
            TraceStep("rev1", "review", 124000, 1500, 900, escalation_prob=0.70),
            TraceStep("impl1", "implement", 126000, 2000, 1500, escalation_prob=0.35),
            TraceStep("rev2", "review", 128000, 1500, 900, escalation_prob=0.75),
        ],
        "3_high_escalation_cascade": [
            TraceStep("plan1", "plan", 80000, 3000, 1500, escalation_prob=0.85, verifier_cost_usd=0.005, verifier_latency_sec=0.8),
            TraceStep("impl1", "implement", 85000, 3500, 2500, escalation_prob=0.75, verifier_cost_usd=0.005, verifier_latency_sec=0.8),
            TraceStep("impl2", "implement", 90000, 3000, 2200, escalation_prob=0.70, verifier_cost_usd=0.005, verifier_latency_sec=0.8),
            TraceStep("rev1", "review", 92000, 2500, 1400, escalation_prob=0.80, verifier_cost_usd=0.005, verifier_latency_sec=0.8),
        ],
        "4_weak_planner_rework_trap": [
            TraceStep("plan1", "plan", 12000, 2000, 1200, escalation_prob=0.85, weak_plan_defect_prob=0.35, rework_multiplier=1.5),
            TraceStep("impl1", "implement", 20000, 4000, 4000, escalation_prob=0.30),
            TraceStep("impl2", "implement", 25000, 4000, 4500, escalation_prob=0.30),
            TraceStep("rev1", "review", 30000, 3000, 2000, escalation_prob=0.60),
        ],
    }


def format_report_text(title: str, result: Dict[str, Any]) -> str:
    lines = [f"=== {title} (steps={result['step_count']}, ttl={result['cache_ttl_sec']}s) ==="]
    lines.append(
        f"{'Strategy':<28} {'Cost($)':>10} {'vs Frontier':>12} {'Latency(s)':>11} {'CachePen($)':>12}"
    )
    for name, data in result["strategies"].items():
        pct = result["savings_vs_all_frontier_pct"][name]
        pen = data.get("cache_miss_penalty_usd", 0.0)
        lines.append(
            f"{name:<28} {data['total_cost_usd']:>10.4f} {pct:>+11.1f}% "
            f"{data['total_latency_sec']:>11.2f} {pen:>12.4f}"
        )
    casc = result["strategies"]["cheap_to_frontier_cascade"]
    lines.append(
        f"Cascade Break-Even p*: {casc['aggregate_breakeven_p_star']:.3f} "
        f"| Mean p: {casc['mean_escalation_prob']:.3f} "
        f"| Steps over p*: {casc['over_breakeven_steps']}/{result['step_count']}"
    )
    rw = result["weak_planner_rework"]
    if rw["applicable"]:
        lines.append(
            f"Weak-Planner Rework: plan_save=${rw['plan_savings_usd']:.4f} vs "
            f"expected_rework=${rw['expected_rework_cost_usd']:.4f} "
            f"-> net_delta=${rw['net_delta_usd']:+.4f} ({rw['verdict']})"
        )
    lines.append(
        f"Cheapest: {result['cheapest_strategy']} | Fastest: {result['fastest_strategy']}"
    )
    return "\n".join(lines)


def parse_paired_manifest(path: Path) -> Dict[str, Any]:
    """Load and strictly validate an offline paired cross-model trajectory manifest."""
    if not path.exists():
        raise FileNotFoundError(f"Paired manifest not found: {path}")
    if not path.is_file():
        raise ValueError(f"Paired manifest path is not a file: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Paired manifest malformed JSON ({exc.msg})") from exc
    if not isinstance(data, dict):
        raise ValueError("Paired manifest root must be a JSON object")

    pairs = data.get("model_pairs")
    instances = data.get("instances")
    if not isinstance(pairs, list) or not pairs:
        raise ValueError("Paired manifest must contain a non-empty 'model_pairs' list")
    if not isinstance(instances, list) or not instances:
        raise ValueError("Paired manifest must contain a non-empty 'instances' list")

    required_models = set()
    for idx, pair in enumerate(pairs):
        if not isinstance(pair, dict):
            raise ValueError(f"model_pairs[{idx}] must be an object")
        for key in ("pair_id", "label", "cheap_model", "frontier_model"):
            val = pair.get(key)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"model_pairs[{idx}].{key} must be a non-empty string")
        required_models.add(pair["cheap_model"])
        required_models.add(pair["frontier_model"])

    for idx, inst in enumerate(instances):
        if not isinstance(inst, dict):
            raise ValueError(f"instances[{idx}] must be an object")
        iid = inst.get("instance_id")
        if not isinstance(iid, str) or not iid.strip():
            raise ValueError(f"instances[{idx}].instance_id must be a non-empty string")
        models = inst.get("models")
        if not isinstance(models, dict):
            raise ValueError(f"instances[{idx}].models must be an object")
        for m in required_models:
            if m not in models or not isinstance(models[m], dict):
                raise ValueError(f"instances[{idx}] ({iid}) missing model record '{m}'")
            rec = models[m]
            if not isinstance(rec.get("resolved"), bool):
                raise ValueError(f"instances[{idx}].models['{m}'].resolved must be boolean")
            if not isinstance(rec.get("exit_status"), str) or not rec["exit_status"].strip():
                raise ValueError(f"instances[{idx}].models['{m}'].exit_status must be non-empty string")
            calls = rec.get("api_calls")
            if isinstance(calls, bool) or not isinstance(calls, int) or calls < 0:
                raise ValueError(f"instances[{idx}].models['{m}'].api_calls must be non-negative int")
            cost = rec.get("instance_cost_usd")
            if isinstance(cost, bool) or not isinstance(cost, (int, float)) or math.isnan(float(cost)) or float(cost) < 0.0:
                raise ValueError(f"instances[{idx}].models['{m}'].instance_cost_usd must be non-negative number")
    return data


def _load_ab_eval_arm_jsonl(path: Path, arm_tag: str) -> Dict[str, Dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"{arm_tag} JSONL not found: {path}")
    if not path.is_file():
        raise ValueError(f"{arm_tag} JSONL path is not a file: {path}")
    by_task: Dict[str, Dict[str, Any]] = {}
    for idx, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{arm_tag} line {idx}: malformed JSON ({exc.msg})") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"{arm_tag} line {idx}: expected JSON object")
        tid = obj.get("task_id") or obj.get("instance_id")
        if not isinstance(tid, str) or not tid.strip():
            raise ValueError(f"{arm_tag} line {idx}: missing non-empty 'task_id'")
        tid = tid.strip()
        if tid in by_task:
            raise ValueError(f"{arm_tag} line {idx}: duplicate task_id '{tid}'")
        if obj.get("known_bad_rejected") is False:
            raise ValueError(f"{arm_tag} task '{tid}' failed Known-Bad Mutation calibration (known_bad_rejected=false)")
        resolved_val = obj.get("verified_pass") if "verified_pass" in obj else obj.get("resolved")
        if not isinstance(resolved_val, bool):
            raise ValueError(f"{arm_tag} task '{tid}': 'verified_pass'/'resolved' must be boolean")
        cost = obj.get("cost_usd") if "cost_usd" in obj else obj.get("instance_cost_usd")
        if cost is None or isinstance(cost, bool) or not isinstance(cost, (int, float)) or math.isnan(float(cost)) or float(cost) < 0.0:
            raise ValueError(f"{arm_tag} task '{tid}': 'cost_usd' must be a known non-negative number, got {cost!r}")
        calls = obj.get("api_calls", obj.get("steps", 1))
        if isinstance(calls, bool) or not isinstance(calls, int) or calls < 0:
            raise ValueError(f"{arm_tag} task '{tid}': 'api_calls' must be a non-negative integer")
        exit_status = str(obj.get("exit_status") or "Submitted").strip()
        if not exit_status:
            raise ValueError(f"{arm_tag} task '{tid}': 'exit_status' must be non-empty")
        by_task[tid] = {
            "resolved": resolved_val,
            "exit_status": exit_status,
            "api_calls": calls,
            "instance_cost_usd": float(cost),
        }
    if not by_task:
        raise ValueError(f"{arm_tag} JSONL is empty: {path}")
    return by_task


def build_paired_manifest_from_ab_jsonl(
    cheap_path: Path,
    frontier_path: Path,
    label: Optional[str] = None,
) -> Dict[str, Any]:
    """Bridge unmodified docs/22 `run_ab_eval.py --export-jsonl-dir` arm JSONLs into `evaluate_paired_manifest`."""
    cheap_map = _load_ab_eval_arm_jsonl(cheap_path, "cheap_arm")
    frontier_map = _load_ab_eval_arm_jsonl(frontier_path, "frontier_arm")
    if set(cheap_map.keys()) != set(frontier_map.keys()):
        only_c = sorted(set(cheap_map.keys()) - set(frontier_map.keys()))
        only_f = sorted(set(frontier_map.keys()) - set(cheap_map.keys()))
        raise ValueError(f"Mismatched task_id sets between cheap and frontier JSONL (only_cheap={only_c}, only_frontier={only_f})")

    c_name = cheap_path.stem or "cheap_arm"
    f_name = frontier_path.stem or "frontier_arm"
    if c_name == f_name:
        c_name = f"{c_name}_cheap"
        f_name = f"{f_name}_frontier"
    pair_label = label or f"{c_name} -> {f_name}"

    instances: List[Dict[str, Any]] = []
    for tid in cheap_map:
        instances.append(
            {
                "instance_id": tid,
                "models": {
                    c_name: cheap_map[tid],
                    f_name: frontier_map[tid],
                },
            }
        )
    return {
        "dataset": "ab-eval-paired-jsonl",
        "license": "local-verified",
        "model_pairs": [
            {
                "pair_id": f"{c_name}__to__{f_name}",
                "label": pair_label,
                "cheap_model": c_name,
                "frontier_model": f_name,
            }
        ],
        "instances": instances,
    }


def _summarize_raw_trace_for_paired_replay(path: Path) -> Tuple[str, Dict[str, Any]]:
    if _has_link_or_junction_component(path):
        raise PathEscapeError(f"Paired trace path traverses symlink or NTFS junction: {path}")
    if not path.is_file():
        raise FileNotFoundError(f"Paired trace file not found: {path}")
    rows: List[Dict[str, Any]] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        obj = json.loads(s)
        if not isinstance(obj, dict):
            raise ValueError(f"{path.name}:{idx}: expected JSON object")
        rows.append(obj)
    if not rows:
        raise ValueError(f"Empty trace file: {path}")

    # Codex CLI `exec --json`
    if any(r.get("type") in ("thread.started", "turn.completed") for r in rows):
        model_name = "gpt-6.2-sol"
        cost_usd = 0.0
        turns = 0
        has_top_error = any(r.get("type") in ("error", "turn.failed") for r in rows)
        last_cmd_ec = 0
        for r in rows:
            if r.get("type") == "thread.started" and r.get("model"):
                model_name = str(r["model"])
            elif r.get("type") == "item.completed" and isinstance(r.get("item"), dict):
                it = r["item"]
                if it.get("type") == "command_execution":
                    ec = it.get("exit_code")
                    if ec is not None and not isinstance(ec, bool):
                        last_cmd_ec = int(ec)
            elif r.get("type") == "turn.completed":
                turns += 1
                u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
                raw_in = max(0, int(u.get("input_tokens") or 0))
                cr = max(0, int(u.get("cached_input_tokens") or 0))
                cw = max(0, int(u.get("cache_write_input_tokens") or 0))
                out_tok = max(0, int(u.get("output_tokens") or 0))
                uncached = max(0, raw_in - cr - cw)
                if u.get("cost_usd") is not None:
                    cost_usd += float(u["cost_usd"])
                else:
                    cost_usd += (uncached * 2.0 + cw * 2.5 + cr * 0.20 + out_tok * 10.0) / 1_000_000.0
        exit_status = "Error" if (has_top_error or turns == 0) else "Submitted"
        resolved = exit_status == "Submitted" and last_cmd_ec == 0
        return model_name, {
            "resolved": resolved,
            "exit_status": exit_status,
            "instance_cost_usd": round(cost_usd, 6),
            "api_calls": max(1, turns),
        }

    # Claude Code `stream-json` or project session JSONL
    model_name = "claude-model"
    res_rec = next((r for r in reversed(rows) if r.get("type") == "result"), None)
    unrecovered_verify_err = False
    turn_cost = 0.0
    asst_cnt = 0
    pos_res: List[Tuple[str, bool]] = []
    res_by_id: Dict[str, Tuple[str, bool]] = {}
    for r in rows:
        if r.get("type") in ("init", "system") and r.get("model"):
            model_name = str(r["model"])
        msg = r.get("message") if isinstance(r.get("message"), dict) else r
        role = r.get("role") or msg.get("role") or (r.get("type") if r.get("type") in ("assistant", "user") else None)
        if role == "user" and isinstance(msg.get("content"), list):
            for blk in msg["content"]:
                if isinstance(blk, dict) and (blk.get("type") == "tool_result" or "tool_result" in blk):
                    raw_c = blk.get("content") if blk.get("type") == "tool_result" else blk.get("tool_result")
                    txt = _flatten_content(raw_c)
                    err = bool(blk.get("is_error"))
                    tid = blk.get("tool_use_id")
                    if isinstance(tid, str) and tid:
                        res_by_id[tid] = (txt, err)
                    pos_res.append((txt, err))

    p_cur = 0
    for r in rows:
        msg = r.get("message") if isinstance(r.get("message"), dict) else r
        role = r.get("role") or msg.get("role") or (r.get("type") if r.get("type") == "assistant" else None)
        if role != "assistant":
            continue
        asst_cnt += 1
        if msg.get("model"):
            model_name = str(msg["model"])
        u = msg.get("usage") if isinstance(msg.get("usage"), dict) else None
        if isinstance(u, dict):
            ml = model_name.lower()
            ir, cwr, crr, or_ = (1.0, 1.25, 0.10, 5.0) if "haiku" in ml else ((5.0, 6.25, 0.50, 25.0) if "opus" in ml else (3.0, 3.75, 0.30, 15.0))
            turn_cost += (
                int(u.get("input_tokens") or 0) * ir
                + int(u.get("cache_creation_input_tokens") or 0) * cwr
                + int(u.get("cache_read_input_tokens") or 0) * crr
                + int(u.get("output_tokens") or 0) * or_
            ) / 1_000_000.0
        c_list = msg.get("content") if isinstance(msg.get("content"), list) else []
        for blk in c_list:
            if not isinstance(blk, dict):
                continue
            tname = blk.get("name") if blk.get("type") == "tool_use" else (blk.get("tool_use") if isinstance(blk.get("tool_use"), str) else None)
            if not tname:
                continue
            inp = blk.get("input") if isinstance(blk.get("input"), dict) else {}
            cmd_str = str(inp.get("command") or "")
            tid = str(blk["id"]) if blk.get("id") else None
            if tid and tid in res_by_id:
                tr_txt, tr_err = res_by_id[tid]
            elif p_cur < len(pos_res):
                tr_txt, tr_err = pos_res[p_cur]
            else:
                tr_txt, tr_err = ("", False)
            p_cur += 1
            if str(tname).lower() == "bash":
                ec_m = re.search(r"Exit code:?\s*(-?\d+)", tr_txt)
                ec = int(ec_m.group(1)) if ec_m else 0
                is_ver_cmd = bool(cmd_str and _VERIFY_CMD_RE.search(cmd_str)) and "--version" not in cmd_str
                if tr_err or ec != 0:
                    if is_ver_cmd or ec == 127:
                        unrecovered_verify_err = True
                elif is_ver_cmd and "No module named" not in tr_txt:
                    unrecovered_verify_err = False

    is_err = bool(res_rec.get("is_error")) if isinstance(res_rec, dict) else False
    cost_final = float(res_rec["total_cost_usd"]) if (isinstance(res_rec, dict) and res_rec.get("total_cost_usd") is not None) else turn_cost
    api_calls = int(res_rec.get("num_turns") or asst_cnt or 1) if isinstance(res_rec, dict) else max(1, asst_cnt)
    exit_status = "Error" if is_err else "Submitted"
    resolved = exit_status == "Submitted" and not unrecovered_verify_err
    return model_name, {
        "resolved": resolved,
        "exit_status": exit_status,
        "instance_cost_usd": round(cost_final, 6),
        "api_calls": max(1, api_calls),
    }


def build_paired_manifest_from_trace_dirs(
    cheap_dir: Path,
    frontier_dir: Path,
    label: Optional[str] = None,
) -> Dict[str, Any]:
    """Pair raw Claude Code / Codex CLI session JSONL transcripts across two directories by filename stem."""
    if _has_link_or_junction_component(cheap_dir) or _has_link_or_junction_component(frontier_dir):
        raise PathEscapeError("Paired trace directory traverses symlink or NTFS junction")
    if not cheap_dir.is_dir():
        raise FileNotFoundError(f"Cheap traces directory not found: {cheap_dir}")
    if not frontier_dir.is_dir():
        raise FileNotFoundError(f"Frontier traces directory not found: {frontier_dir}")

    cheap_files = {p.stem: p for p in sorted(cheap_dir.glob("*.jsonl"))}
    front_files = {p.stem: p for p in sorted(frontier_dir.glob("*.jsonl"))}
    if not cheap_files or not front_files:
        raise ValueError("Paired trace directories must contain at least one *.jsonl file")
    if set(cheap_files.keys()) != set(front_files.keys()):
        only_c = sorted(set(cheap_files.keys()) - set(front_files.keys()))
        only_f = sorted(set(front_files.keys()) - set(cheap_files.keys()))
        raise ValueError(f"Mismatched trace stems between directories (only_cheap={only_c}, only_frontier={only_f})")

    c_model = "cheap_arm"
    f_model = "frontier_arm"
    c_entries: Dict[str, Dict[str, Any]] = {}
    f_entries: Dict[str, Dict[str, Any]] = {}
    for stem in sorted(cheap_files.keys()):
        cm_i, c_rec = _summarize_raw_trace_for_paired_replay(cheap_files[stem])
        fm_i, f_rec = _summarize_raw_trace_for_paired_replay(front_files[stem])
        c_model = cm_i
        f_model = fm_i
        c_entries[stem] = c_rec
        f_entries[stem] = f_rec

    if c_model == f_model:
        c_model = f"{c_model}_arm_a"
        f_model = f"{f_model}_arm_b"
    pair_label = label or f"{c_model} -> {f_model}"
    instances = [
        {
            "instance_id": stem,
            "models": {
                c_model: c_entries[stem],
                f_model: f_entries[stem],
            },
        }
        for stem in sorted(c_entries.keys())
    ]
    return {
        "dataset": "multi-client-raw-paired-traces",
        "license": "local-verified",
        "model_pairs": [
            {
                "pair_id": f"{c_model}__to__{f_model}",
                "label": pair_label,
                "cheap_model": c_model,
                "frontier_model": f_model,
            }
        ],
        "instances": instances,
    }


def evaluate_paired_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Replay Always-Frontier, Oracle-Verified Cascade, and No-Oracle Cascade on paired traces."""
    instances = manifest["instances"]
    n = len(instances)
    pair_reports: List[Dict[str, Any]] = []

    for pair in manifest["model_pairs"]:
        cm = pair["cheap_model"]
        fm = pair["frontier_model"]

        c_pass = 0
        c_cost = 0.0
        c_calls = 0
        f_pass = 0
        f_cost = 0.0
        f_calls = 0

        oc_pass = 0
        oc_cost = 0.0
        oc_esc = 0
        oc_esc_frontier_cost = 0.0
        oc_no_esc_frontier_cost = 0.0

        no_pass = 0
        no_cost = 0.0
        no_esc = 0
        silent_wrong = 0

        both_win = 0
        cheap_only_win = 0
        frontier_only_win = 0
        both_fail = 0

        for inst in instances:
            cr = inst["models"][cm]
            fr = inst["models"][fm]
            cc = float(cr["instance_cost_usd"])
            fc = float(fr["instance_cost_usd"])
            c_cost += cc
            f_cost += fc
            c_calls += int(cr["api_calls"])
            f_calls += int(fr["api_calls"])

            c_ok = bool(cr["resolved"])
            f_ok = bool(fr["resolved"])
            if c_ok:
                c_pass += 1
            if f_ok:
                f_pass += 1

            if c_ok and f_ok:
                both_win += 1
            elif c_ok and not f_ok:
                cheap_only_win += 1
            elif (not c_ok) and f_ok:
                frontier_only_win += 1
            else:
                both_fail += 1

            # Strategy (b): Oracle-Verified Cascade (deterministic test oracle catches unresolved cheap patch)
            if c_ok:
                oc_pass += 1
                oc_cost += cc
                oc_no_esc_frontier_cost += fc
            else:
                oc_esc += 1
                oc_cost += cc + fc
                oc_esc_frontier_cost += fc
                if f_ok:
                    oc_pass += 1

            # Strategy (c): No-Oracle Cascade (escalates ONLY when cheap exits abnormally, i.e. != Submitted)
            if cr["exit_status"] == "Submitted":
                no_cost += cc
                if c_ok:
                    no_pass += 1
                else:
                    silent_wrong += 1
            else:
                no_esc += 1
                no_cost += cc + fc
                if f_ok:
                    no_pass += 1

        p_real = oc_esc / n
        p_star_avg = (1.0 - (c_cost / f_cost)) if f_cost > 0.0 else 0.0
        w_esc = (oc_esc_frontier_cost / f_cost) if f_cost > 0.0 else 0.0
        oc_savings_pct = ((f_cost - oc_cost) / f_cost * 100.0) if f_cost > 0.0 else 0.0
        no_savings_pct = ((f_cost - no_cost) / f_cost * 100.0) if f_cost > 0.0 else 0.0
        naive_savings_pct = (p_star_avg - p_real) * 100.0
        selection_bias_tax_pct = (w_esc - p_real) * 100.0

        avg_f_esc = (oc_esc_frontier_cost / oc_esc) if oc_esc > 0 else 0.0
        not_esc_cnt = n - oc_esc
        avg_f_not_esc = (oc_no_esc_frontier_cost / not_esc_cnt) if not_esc_cnt > 0 else 0.0
        hard_cost_ratio = (avg_f_esc / avg_f_not_esc) if avg_f_not_esc > 0.0 else 0.0
        price_ratio = (f_cost / c_cost) if c_cost > 0.0 else 0.0

        if oc_savings_pct > 0.0:
            verdict = "ORACLE_CASCADE_SAVES_AND_MATCHES_OR_BEATS_FRONTIER"
        elif p_real < p_star_avg:
            verdict = "ORACLE_CASCADE_COST_LOSS_DESPITE_P_BELOW_P_STAR"
        else:
            verdict = "ORACLE_CASCADE_COST_LOSS_HIGH_ESCALATION"

        pair_reports.append(
            {
                "pair_id": pair["pair_id"],
                "label": pair["label"],
                "cheap_model": cm,
                "frontier_model": fm,
                "instance_count": n,
                "frontier_to_cheap_cost_ratio": round(price_ratio, 2),
                "always_cheap": {
                    "passed": c_pass,
                    "pass_rate": round(c_pass / n, 4),
                    "total_cost_usd": round(c_cost, 6),
                    "avg_cost_usd": round(c_cost / n, 6),
                    "avg_api_calls": round(c_calls / n, 2),
                },
                "always_frontier": {
                    "passed": f_pass,
                    "pass_rate": round(f_pass / n, 4),
                    "total_cost_usd": round(f_cost, 6),
                    "avg_cost_usd": round(f_cost / n, 6),
                    "avg_api_calls": round(f_calls / n, 2),
                },
                "oracle_verified_cascade": {
                    "passed": oc_pass,
                    "pass_rate": round(oc_pass / n, 4),
                    "total_cost_usd": round(oc_cost, 6),
                    "savings_vs_frontier_pct": round(oc_savings_pct, 2),
                    "escalated_count": oc_esc,
                    "p_real": round(p_real, 4),
                    "p_star_avg": round(p_star_avg, 4),
                    "cost_weighted_escalation_share": round(w_esc, 4),
                    "naive_predicted_savings_pct": round(naive_savings_pct, 2),
                    "selection_bias_tax_pct": round(selection_bias_tax_pct, 2),
                    "avg_frontier_cost_escalated_usd": round(avg_f_esc, 6),
                    "avg_frontier_cost_not_escalated_usd": round(avg_f_not_esc, 6),
                    "hard_instance_cost_ratio": round(hard_cost_ratio, 2),
                },
                "no_oracle_exit_cascade": {
                    "passed": no_pass,
                    "pass_rate": round(no_pass / n, 4),
                    "pass_rate_delta_vs_frontier_pp": round((no_pass - f_pass) / n * 100.0, 2),
                    "total_cost_usd": round(no_cost, 6),
                    "savings_vs_frontier_pct": round(no_savings_pct, 2),
                    "escalated_count": no_esc,
                    "escalation_rate": round(no_esc / n, 4),
                    "silent_wrong_patch_count": silent_wrong,
                    "silent_wrong_patch_rate": round(silent_wrong / n, 4),
                },
                "complementarity": {
                    "both_win": both_win,
                    "cheap_only_win": cheap_only_win,
                    "frontier_only_win": frontier_only_win,
                    "both_fail": both_fail,
                },
                "verdict": verdict,
            }
        )

    return {
        "dataset": manifest.get("dataset", "unknown"),
        "license": manifest.get("license", "unknown"),
        "instance_count": n,
        "pairs": pair_reports,
    }


def format_paired_report_text(report: Dict[str, Any]) -> str:
    lines = [
        f"=== Real Paired Cross-Model Replay ({report['dataset']}, N={report['instance_count']}, license={report['license']}) ==="
    ]
    for p in report["pairs"]:
        ac = p["always_cheap"]
        af = p["always_frontier"]
        oc = p["oracle_verified_cascade"]
        no = p["no_oracle_exit_cascade"]
        comp = p["complementarity"]
        n = p["instance_count"]
        lines.append("")
        lines.append(
            f"--- {p['label']} (Frontier/Cheap cost ratio={p['frontier_to_cheap_cost_ratio']:.2f}x) ---"
        )
        lines.append(
            f"{'Strategy':<28} {'Pass':>12} {'Cost($)':>10} {'vs Frontier':>12} {'Notes'}"
        )
        lines.append(
            f"{'always_cheap':<28} {ac['passed']:>2}/{n:<2} ({ac['pass_rate']*100:>4.1f}%) "
            f"{ac['total_cost_usd']:>10.4f} {((af['total_cost_usd']-ac['total_cost_usd'])/af['total_cost_usd']*100 if af['total_cost_usd']>0 else 0):>+11.1f}% "
            f"avg_calls={ac['avg_api_calls']:.1f}"
        )
        lines.append(
            f"{'always_frontier':<28} {af['passed']:>2}/{n:<2} ({af['pass_rate']*100:>4.1f}%) "
            f"{af['total_cost_usd']:>10.4f} {'+0.0%':>12} avg_calls={af['avg_api_calls']:.1f}"
        )
        lines.append(
            f"{'oracle_verified_cascade':<28} {oc['passed']:>2}/{n:<2} ({oc['pass_rate']*100:>4.1f}%) "
            f"{oc['total_cost_usd']:>10.4f} {oc['savings_vs_frontier_pct']:>+11.1f}% "
            f"p_real={oc['p_real']*100:.1f}%, w_esc={oc['cost_weighted_escalation_share']*100:.1f}%, p*_avg={oc['p_star_avg']*100:.1f}%"
        )
        lines.append(
            f"{'no_oracle_exit_cascade':<28} {no['passed']:>2}/{n:<2} ({no['pass_rate']*100:>4.1f}%) "
            f"{no['total_cost_usd']:>10.4f} {no['savings_vs_frontier_pct']:>+11.1f}% "
            f"esc={no['escalated_count']}/{n}, silent_wrong={no['silent_wrong_patch_count']}/{n} ({no['silent_wrong_patch_rate']*100:.1f}%)"
        )
        lines.append(
            f"Difficulty-Cost Bias: escalated frontier avg=${oc['avg_frontier_cost_escalated_usd']:.4f} vs "
            f"non-escalated=${oc['avg_frontier_cost_not_escalated_usd']:.4f} ({oc['hard_instance_cost_ratio']:.2f}x) | "
            f"naive_pred={oc['naive_predicted_savings_pct']:+.1f}% vs actual={oc['savings_vs_frontier_pct']:+.1f}% "
            f"(selection_bias_tax={oc['selection_bias_tax_pct']:+.1f}pp)"
        )
        lines.append(
            f"Complementarity: both_win={comp['both_win']}, cheap_only={comp['cheap_only_win']}, "
            f"frontier_only={comp['frontier_only_win']}, both_fail={comp['both_fail']} | Verdict: {p['verdict']}"
        )
    return "\n".join(lines)


def run_selftest(as_json: bool = False) -> int:
    """Run 32 assert-free regression tests (safe under python -O)."""
    failures: List[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        if not condition:
            failures.append(f"FAIL [{name}]: {detail}")

    # 1. Warm cache cheaper than cold cache write on same tier
    c_cold, _, pen_cold = call_cost_and_latency(DEFAULT_TIERS["frontier"], 100000, 1000, 500, False)
    c_warm, _, pen_warm = call_cost_and_latency(DEFAULT_TIERS["frontier"], 100000, 1000, 500, True)
    check("01_warm_cheaper_than_cold", c_warm < c_cold and pen_warm == 0.0 and pen_cold > 0.5, f"warm={c_warm}, cold={c_cold}")

    # 2. Exact break-even formula sanity
    p_star = compute_cascade_breakeven(1.0, 0.1, 0.05, 1.0)
    check("02_breakeven_formula", abs(p_star - 0.85) < 1e-9, f"got {p_star}")

    # 3. Break-even drops below 0 when cheap + verifier already exceeds warm frontier
    p_star_neg = compute_cascade_breakeven(0.05, 0.06, 0.01, 0.50)
    check("03_breakeven_negative_when_warm_frontier_wins", p_star_neg < 0.0, f"got {p_star_neg}")

    # 4. Zero escalation frontier cost returns 0.0 safely (no ZeroDivisionError)
    check("04_breakeven_zero_denom_safe", compute_cascade_breakeven(1.0, 0.1, 0.0, 0.0) == 0.0)

    # 5. Healthy isolated role routing beats all_frontier
    scenarios = build_synthetic_scenarios()
    r1 = evaluate_trace(scenarios["1_healthy_isolated_role_routing"])
    check(
        "05_isolated_routing_saves_vs_frontier",
        r1["strategies"]["role_routing_cache_aware"]["total_cost_usd"]
        < r1["strategies"]["all_frontier"]["total_cost_usd"]
        and r1["strategies"]["role_routing_cache_aware"]["isolated_dispatches"] == 3,
        str(r1["savings_vs_all_frontier_pct"]),
    )

    # 6. Mid-session cache thrash: naive switch costs MORE than staying on all_frontier
    r2 = evaluate_trace(scenarios["2_mid_session_cache_thrash"])
    check(
        "06_naive_mid_session_switch_costs_more_than_frontier",
        r2["strategies"]["role_routing_naive"]["total_cost_usd"]
        > r2["strategies"]["all_frontier"]["total_cost_usd"],
        f"naive={r2['strategies']['role_routing_naive']['total_cost_usd']} vs frontier={r2['strategies']['all_frontier']['total_cost_usd']}",
    )

    # 7. Cache-aware stickiness beats naive mid-session thrashing
    check(
        "07_cache_aware_beats_naive_on_thrash",
        r2["strategies"]["role_routing_cache_aware"]["total_cost_usd"]
        < r2["strategies"]["role_routing_naive"]["total_cost_usd"]
        and r2["strategies"]["role_routing_cache_aware"]["stickiness_overrides"] >= 1,
        f"aware={r2['strategies']['role_routing_cache_aware']}",
    )

    # 8. High-escalation cascade costs MORE and is SLOWER than all_frontier
    r3 = evaluate_trace(scenarios["3_high_escalation_cascade"])
    check(
        "08_high_escalation_cascade_loses_cost_and_latency",
        r3["strategies"]["cheap_to_frontier_cascade"]["total_cost_usd"]
        > r3["strategies"]["all_frontier"]["total_cost_usd"]
        and r3["strategies"]["cheap_to_frontier_cascade"]["total_latency_sec"]
        > r3["strategies"]["all_frontier"]["total_latency_sec"]
        and r3["strategies"]["cheap_to_frontier_cascade"]["over_breakeven_steps"] >= 3
        and r3["strategies"]["cheap_to_frontier_cascade"]["mean_escalation_prob"]
        > r3["strategies"]["cheap_to_frontier_cascade"]["aggregate_breakeven_p_star"],
        str(r3["strategies"]["cheap_to_frontier_cascade"]),
    )

    # 9. Low-escalation cold trace: cascade saves vs all_frontier
    low_esc = [
        TraceStep("s1", "navigate", 5000, 1000, 500, escalation_prob=0.05, elapsed_since_prev_sec=400.0),
        TraceStep("s2", "implement", 5000, 1200, 800, escalation_prob=0.05, elapsed_since_prev_sec=400.0),
    ]
    r_low = evaluate_trace(low_esc)
    check(
        "09_low_escalation_cascade_saves",
        r_low["strategies"]["cheap_to_frontier_cascade"]["total_cost_usd"]
        < r_low["strategies"]["all_frontier"]["total_cost_usd"]
        and r_low["strategies"]["cheap_to_frontier_cascade"]["over_breakeven_steps"] == 0,
        str(r_low["savings_vs_all_frontier_pct"]),
    )

    # 10. Weak-planner rework amplification triggers loss verdict
    r4 = evaluate_trace(scenarios["4_weak_planner_rework_trap"])
    rw4 = r4["weak_planner_rework"]
    check(
        "10_weak_planner_rework_amplification_loss",
        rw4["applicable"] and rw4["net_delta_usd"] > 0 and rw4["verdict"] == "REWORK_AMPLIFICATION_LOSS",
        str(rw4),
    )

    # 11. TTL expiration resets warm cache in all_frontier
    ttl_steps = [
        TraceStep("s1", "plan", 50000, 1000, 500, elapsed_since_prev_sec=0.0),
        TraceStep("s2", "implement", 50000, 1000, 500, elapsed_since_prev_sec=600.0),
    ]
    r_ttl = simulate_all_frontier(ttl_steps, cache_ttl_sec=300.0)
    check("11_ttl_expiry_forces_cache_miss", r_ttl["cache_hits"] == 0 and r_ttl["cache_misses"] == 2, str(r_ttl))

    # 12. Zero-prefix boundary produces zero cache penalty
    zero_steps = [TraceStep("z1", "implement", 0, 1000, 500, escalation_prob=0.0)]
    r_zero = evaluate_trace(zero_steps)
    check(
        "12_zero_prefix_boundary",
        r_zero["strategies"]["all_frontier"]["cache_miss_penalty_usd"] == 0.0
        and r_zero["weak_planner_rework"]["verdict"] == "NO_PLAN_STEP",
    )

    # 13. Valid JSONL round-trip via temp file
    with tempfile.TemporaryDirectory() as tmpdir:
        p_ok = Path(tmpdir) / "ok.jsonl"
        p_ok.write_text(
            '{"step_id":"a","role":"plan","shared_prefix_tokens":1000,"new_input_tokens":500,"output_tokens":300}\n'
            '{"step_id":"b","role":"implement","shared_prefix_tokens":2000,"new_input_tokens":500,"output_tokens":400}\n',
            encoding="utf-8",
        )
        parsed = parse_trace_jsonl(p_ok)
        check("13_valid_jsonl_parse", len(parsed) == 2 and parsed[0].role == "plan")

        # 14. Missing file raises FileNotFoundError
        missing_ok = False
        try:
            parse_trace_jsonl(Path(tmpdir) / "does_not_exist.jsonl")
        except FileNotFoundError:
            missing_ok = True
        check("14_missing_file_rejected", missing_ok)

        # 15. Empty / malformed JSONL rejected with ValueError
        p_empty = Path(tmpdir) / "empty.jsonl"
        p_empty.write_text("\n# comment only\n", encoding="utf-8")
        empty_ok = False
        try:
            parse_trace_jsonl(p_empty)
        except ValueError:
            empty_ok = True
        p_bad_json = Path(tmpdir) / "bad.jsonl"
        p_bad_json.write_text("{not valid json}\n", encoding="utf-8")
        bad_json_ok = False
        try:
            parse_trace_jsonl(p_bad_json)
        except ValueError:
            bad_json_ok = True
        check("15_empty_and_malformed_jsonl_rejected", empty_ok and bad_json_ok)

        # 16. Invalid role & out-of-range escalation_prob rejected
        p_bad_role = Path(tmpdir) / "bad_role.jsonl"
        p_bad_role.write_text(
            '{"step_id":"x","role":"unknown_role","shared_prefix_tokens":100,"new_input_tokens":10,"output_tokens":10}\n',
            encoding="utf-8",
        )
        bad_role_ok = False
        try:
            parse_trace_jsonl(p_bad_role)
        except ValueError:
            bad_role_ok = True

        p_bad_prob = Path(tmpdir) / "bad_prob.jsonl"
        p_bad_prob.write_text(
            '{"step_id":"y","role":"plan","shared_prefix_tokens":100,"new_input_tokens":10,"output_tokens":10,"escalation_prob":1.5}\n',
            encoding="utf-8",
        )
        bad_prob_ok = False
        try:
            parse_trace_jsonl(p_bad_prob)
        except ValueError:
            bad_prob_ok = True
        check("16_invalid_role_and_prob_rejected", bad_role_ok and bad_prob_ok)

        # 17. Real paired public corpus loads and satisfies empirical invariants
        real_manifest = parse_paired_manifest(DEFAULT_PAIRED_MANIFEST)
        real_rep = evaluate_paired_manifest(real_manifest)
        p0 = real_rep["pairs"][0]
        p1 = real_rep["pairs"][1]
        check(
            "17_replay_paired_real_corpus_invariants",
            real_rep["instance_count"] >= 30
            and len(real_rep["pairs"]) >= 2
            and p0["oracle_verified_cascade"]["pass_rate"] >= p0["always_frontier"]["pass_rate"]
            and p1["oracle_verified_cascade"]["pass_rate"] >= p1["always_frontier"]["pass_rate"]
            and p0["no_oracle_exit_cascade"]["silent_wrong_patch_count"] > 0
            and p1["no_oracle_exit_cascade"]["silent_wrong_patch_count"] > 0
            and p0["oracle_verified_cascade"]["cost_weighted_escalation_share"]
            > p0["oracle_verified_cascade"]["p_real"]
            and p0["verdict"] == "ORACLE_CASCADE_COST_LOSS_DESPITE_P_BELOW_P_STAR"
            and p1["verdict"] == "ORACLE_CASCADE_SAVES_AND_MATCHES_OR_BEATS_FRONTIER",
            f"p0={p0['verdict']}, p1={p1['verdict']}",
        )

        # 18. Boundary: selection-bias paradox (p_real < p_star_avg yet w_esc > p_star_avg -> cost loss)
        paradox_manifest = {
            "dataset": "synthetic-paradox",
            "license": "MIT",
            "model_pairs": [
                {
                    "pair_id": "p",
                    "label": "Cheap -> Frontier",
                    "cheap_model": "c",
                    "frontier_model": "f",
                }
            ],
            "instances": [
                {
                    "instance_id": "easy_1",
                    "models": {
                        "c": {"resolved": True, "exit_status": "Submitted", "api_calls": 5, "instance_cost_usd": 0.40},
                        "f": {"resolved": True, "exit_status": "Submitted", "api_calls": 5, "instance_cost_usd": 0.40},
                    },
                },
                {
                    "instance_id": "hard_1",
                    "models": {
                        "c": {"resolved": False, "exit_status": "Submitted", "api_calls": 10, "instance_cost_usd": 0.40},
                        "f": {"resolved": True, "exit_status": "Submitted", "api_calls": 20, "instance_cost_usd": 1.60},
                    },
                },
            ],
        }
        rep_paradox = evaluate_paired_manifest(paradox_manifest)["pairs"][0]
        check(
            "18_paired_selection_bias_paradox",
            rep_paradox["oracle_verified_cascade"]["p_real"] < rep_paradox["oracle_verified_cascade"]["p_star_avg"]
            and rep_paradox["oracle_verified_cascade"]["cost_weighted_escalation_share"]
            > rep_paradox["oracle_verified_cascade"]["p_star_avg"]
            and rep_paradox["oracle_verified_cascade"]["savings_vs_frontier_pct"] < 0.0
            and rep_paradox["verdict"] == "ORACLE_CASCADE_COST_LOSS_DESPITE_P_BELOW_P_STAR",
            str(rep_paradox["oracle_verified_cascade"]),
        )

        # 19. Boundary: non-Submitted cheap exit triggers No-Oracle escalation without silent wrong-patch
        abnormal_manifest = {
            "dataset": "synthetic-abnormal",
            "license": "MIT",
            "model_pairs": [
                {
                    "pair_id": "p",
                    "label": "Cheap -> Frontier",
                    "cheap_model": "c",
                    "frontier_model": "f",
                }
            ],
            "instances": [
                {
                    "instance_id": "limit_1",
                    "models": {
                        "c": {"resolved": False, "exit_status": "LimitsExceeded", "api_calls": 100, "instance_cost_usd": 0.10},
                        "f": {"resolved": True, "exit_status": "Submitted", "api_calls": 15, "instance_cost_usd": 0.50},
                    },
                }
            ],
        }
        rep_ab = evaluate_paired_manifest(abnormal_manifest)["pairs"][0]
        check(
            "19_paired_non_submitted_triggers_no_oracle_escalation",
            rep_ab["no_oracle_exit_cascade"]["escalated_count"] == 1
            and rep_ab["no_oracle_exit_cascade"]["passed"] == 1
            and rep_ab["no_oracle_exit_cascade"]["silent_wrong_patch_count"] == 0,
            str(rep_ab["no_oracle_exit_cascade"]),
        )

        # 20. Missing paired manifest raises FileNotFoundError
        missing_pm = False
        try:
            parse_paired_manifest(Path(tmpdir) / "no_such_manifest.json")
        except FileNotFoundError:
            missing_pm = True
        check("20_paired_missing_manifest_rejected", missing_pm)

        # 21. Malformed JSON & empty instances manifest rejected with ValueError
        p_bad_pm = Path(tmpdir) / "bad_pm.json"
        p_bad_pm.write_text("{broken json", encoding="utf-8")
        bad_pm_ok = False
        try:
            parse_paired_manifest(p_bad_pm)
        except ValueError:
            bad_pm_ok = True

        p_empty_pm = Path(tmpdir) / "empty_pm.json"
        p_empty_pm.write_text(json.dumps({"model_pairs": [], "instances": []}), encoding="utf-8")
        empty_pm_ok = False
        try:
            parse_paired_manifest(p_empty_pm)
        except ValueError:
            empty_pm_ok = True
        check("21_paired_malformed_and_empty_manifest_rejected", bad_pm_ok and empty_pm_ok)

        # 22. Missing model record or negative cost rejected with ValueError
        p_neg_pm = Path(tmpdir) / "neg_pm.json"
        p_neg_pm.write_text(
            json.dumps(
                {
                    "model_pairs": [{"pair_id": "p", "label": "C->F", "cheap_model": "c", "frontier_model": "f"}],
                    "instances": [
                        {
                            "instance_id": "x1",
                            "models": {
                                "c": {"resolved": True, "exit_status": "Submitted", "api_calls": 1, "instance_cost_usd": -0.5},
                                "f": {"resolved": True, "exit_status": "Submitted", "api_calls": 1, "instance_cost_usd": 1.0},
                            },
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        neg_pm_ok = False
        try:
            parse_paired_manifest(p_neg_pm)
        except ValueError:
            neg_pm_ok = True
        check("22_paired_negative_cost_rejected", neg_pm_ok)

        # 23. UTF-8 BOM trace & paired manifest parsed cleanly
        p_bom_tr = Path(tmpdir) / "bom_trace.jsonl"
        p_bom_tr.write_text(
            '{"step_id":"b1","role":"plan","shared_prefix_tokens":2000,"new_input_tokens":400,"output_tokens":200}\n',
            encoding="utf-8-sig",
        )
        p_bom_pm = Path(tmpdir) / "bom_pm.json"
        p_bom_pm.write_text(json.dumps(paradox_manifest), encoding="utf-8-sig")
        check(
            "23_utf8_bom_trace_and_manifest_supported",
            len(parse_trace_jsonl(p_bom_tr)) == 1 and len(parse_paired_manifest(p_bom_pm)["instances"]) == 2,
        )

        # 24. Real SWE-bench TraceStep JSONL & native .traj.json adapted without manual synthetic role tags
        p_swe = Path(tmpdir) / "swe_steps.jsonl"
        p_swe.write_text(
            json.dumps({"step": 1, "input_tokens": 4000, "output_tokens": 200, "tool_name": "bash", "tool_status": "ok", "files_changed": 0}) + "\n"
            + json.dumps({"step": 2, "input_tokens": 4800, "output_tokens": 300, "tool_name": "bash", "tool_status": "ok", "files_changed": 1}) + "\n",
            encoding="utf-8",
        )
        p_traj = Path(tmpdir) / "mini.traj.json"
        p_traj.write_text(
            json.dumps(
                {
                    "messages": [
                        {"role": "user", "content": "fix bug"},
                        {"role": "assistant", "content": "read", "tool_calls": [{"arguments": {"command": "cat a.py"}}]},
                        {"role": "tool", "content": "Exit code: 0\nx=1"},
                        {"role": "assistant", "content": "patch", "tool_calls": [{"arguments": {"command": "sed -i 's/1/2/' a.py"}}]},
                        {"role": "tool", "content": "Exit code: 0\n"},
                        {"role": "assistant", "content": "verify", "tool_calls": [{"arguments": {"command": "python -m unittest"}}]},
                        {"role": "tool", "content": "Exit code: 0\nRan 1 test"},
                    ]
                }
            ),
            encoding="utf-8",
        )
        swe_parsed = parse_trace_jsonl(p_swe)
        traj_parsed = parse_trace_jsonl(p_traj)
        check(
            "24_swebench_jsonl_and_traj_json_adapted",
            [s.role for s in swe_parsed] == ["navigate", "implement"]
            and [s.role for s in traj_parsed] == ["navigate", "implement", "review"],
            f"swe={[s.role for s in swe_parsed]}, traj={[s.role for s in traj_parsed]}",
        )

        # 25. OTel GenAI {spans:[...]} & docs/02 API usage JSONL adapted cleanly
        p_otel = Path(tmpdir) / "otel.json"
        p_otel.write_text(
            json.dumps(
                {
                    "spans": [
                        {"span_id": "root", "parent_span_id": None, "name": "agent.run", "kind": "session"},
                        {"span_id": "s1", "parent_span_id": "root", "tool_name": "read_file", "usage": {"input_tokens": 800, "cache_write_tokens": 4000, "cache_read_tokens": 0, "output_tokens": 150}},
                        {"span_id": "s2", "parent_span_id": "root", "tool_name": "write_file", "usage": {"input_tokens": 900, "cache_write_tokens": 0, "cache_read_tokens": 4000, "output_tokens": 220}},
                    ]
                }
            ),
            encoding="utf-8",
        )
        otel_parsed = parse_trace_jsonl(p_otel)
        check(
            "25_otel_spans_and_usage_tokens_adapted",
            len(otel_parsed) == 2 and [s.role for s in otel_parsed] == ["navigate", "implement"] and otel_parsed[1].shared_prefix_tokens == 4000,
            str(otel_parsed),
        )

        # 26. docs/22 run_ab_eval.py --cheap-jsonl / --frontier-jsonl paired cascade replay bridge
        p_ab_c = Path(tmpdir) / "cheap.jsonl"
        p_ab_f = Path(tmpdir) / "frontier.jsonl"
        p_ab_c.write_text(
            json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": True, "cost_usd": 0.05}) + "\n"
            + json.dumps({"task_id": "t2", "verified_pass": False, "known_bad_rejected": True, "cost_usd": 0.05}) + "\n",
            encoding="utf-8-sig",
        )
        p_ab_f.write_text(
            json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": True, "cost_usd": 0.50}) + "\n"
            + json.dumps({"task_id": "t2", "verified_pass": True, "known_bad_rejected": True, "cost_usd": 0.50}) + "\n",
            encoding="utf-8-sig",
        )
        ab_manifest = build_paired_manifest_from_ab_jsonl(p_ab_c, p_ab_f)
        ab_rep = evaluate_paired_manifest(ab_manifest)["pairs"][0]
        check(
            "26_ab_eval_paired_jsonl_bridge",
            ab_rep["oracle_verified_cascade"]["passed"] == 2
            and ab_rep["no_oracle_exit_cascade"]["silent_wrong_patch_count"] == 1
            and ab_rep["oracle_verified_cascade"]["savings_vs_frontier_pct"] > 30.0,
            str(ab_rep),
        )

        # 27. ab_eval bridge rejects mismatched task_ids, null cost_usd, and known_bad_rejected=false
        p_ab_null = Path(tmpdir) / "null.jsonl"
        p_ab_null.write_text(json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": True, "cost_usd": None}) + "\n", encoding="utf-8")
        p_ab_uncal = Path(tmpdir) / "uncal.jsonl"
        p_ab_uncal.write_text(
            json.dumps({"task_id": "t1", "verified_pass": True, "known_bad_rejected": False, "cost_usd": 0.05}) + "\n"
            + json.dumps({"task_id": "t2", "verified_pass": True, "known_bad_rejected": True, "cost_usd": 0.05}) + "\n",
            encoding="utf-8",
        )
        p_ab_mis = Path(tmpdir) / "mis.jsonl"
        p_ab_mis.write_text(json.dumps({"task_id": "t_other", "verified_pass": True, "known_bad_rejected": True, "cost_usd": 0.05}) + "\n", encoding="utf-8")
        rej_cnt = 0
        for bad_c in (p_ab_null, p_ab_uncal, p_ab_mis):
            try:
                build_paired_manifest_from_ab_jsonl(bad_c, p_ab_f)
            except ValueError:
                rej_cnt += 1
        check("27_ab_eval_bridge_rejects_invalid_inputs", rej_cnt == 3, f"rej_cnt={rej_cnt}")

        # 28. Zero-arg CLI exits fail-closed with code 2 (no false-green 0)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc_zero = main([])
        check("28_zero_arg_cli_returns_2", rc_zero == 2, f"rc_zero={rc_zero}")

        # 29. Claude Code stream-json with subagent=true maps isolated_subagent & dispatches
        p_cc_sub = Path(tmpdir) / "cc_sub.jsonl"
        p_cc_sub.write_text(
            "\n".join([
                json.dumps({"type": "init", "claude_code_version": "2.1.294", "model": "claude-haiku-5-5", "tools": ["Read", "Edit", "Bash"]}),
                json.dumps({"role": "assistant", "subagent": True, "content": [{"tool_use": "Read", "input": {"file_path": "<repo>/a.py"}}]}),
                json.dumps({"role": "user", "subagent": True, "content": [{"tool_result": "1\tx=1", "is_error": False}]}),
                json.dumps({"role": "assistant", "subagent": False, "content": [{"tool_use": "Edit", "input": {"file_path": "<repo>/a.py"}}]}),
                json.dumps({"role": "user", "subagent": False, "content": [{"tool_result": "updated", "is_error": False}]}),
                json.dumps({"type": "result", "is_error": False, "num_turns": 2, "total_cost_usd": 0.008, "usage": {"input_tokens": 20, "cache_creation_input_tokens": 4000, "cache_read_input_tokens": 12000, "output_tokens": 400}}),
            ]) + "\n",
            encoding="utf-8",
        )
        cc_steps = parse_trace_jsonl(p_cc_sub)
        cc_eval = evaluate_trace(cc_steps)
        check(
            "29_claude_stream_json_subagent_adapted",
            len(cc_steps) == 2
            and cc_steps[0].isolated_subagent is True
            and cc_eval["strategies"]["role_routing_cache_aware"]["isolated_dispatches"] >= 1,
            str(cc_eval["strategies"]["role_routing_cache_aware"]),
        )

        # 30. OpenAI Codex CLI exec --json turns map file_change/command_execution & cached_input_tokens
        p_cx = Path(tmpdir) / "codex.jsonl"
        p_cx.write_text(
            "\n".join([
                json.dumps({"type": "thread.started", "thread_id": "t30", "model": "gpt-6.2-sol"}),
                json.dumps({"type": "turn.started"}),
                json.dumps({"type": "item.completed", "item": {"id": "1", "type": "command_execution", "command": "rg foo src/", "exit_code": 0}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 6000, "cached_input_tokens": 4800, "output_tokens": 120}}),
                json.dumps({"type": "turn.started"}),
                json.dumps({"type": "item.completed", "item": {"id": "2", "type": "file_change", "changes": [{"path": "src/a.ts"}]}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 7000, "cached_input_tokens": 6000, "output_tokens": 180}}),
                json.dumps({"type": "turn.started"}),
                json.dumps({"type": "item.completed", "item": {"id": "3", "type": "command_execution", "command": "pnpm test", "exit_code": 0}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 7500, "cached_input_tokens": 6800, "output_tokens": 90}}),
            ]) + "\n",
            encoding="utf-8",
        )
        cx_steps = parse_trace_jsonl(p_cx)
        check(
            "30_codex_exec_json_roles_and_cache_prefix",
            [s.role for s in cx_steps] == ["navigate", "implement", "review"]
            and cx_steps[0].shared_prefix_tokens == 4800
            and cx_steps[0].new_input_tokens == 1200,
            str(cx_steps),
        )

        # 31. Paired raw trace directory replay catches swallowed non-zero Bash verification under oracle
        c_dir = Path(tmpdir) / "pair_c"
        f_dir = Path(tmpdir) / "pair_f"
        c_dir.mkdir(exist_ok=True)
        f_dir.mkdir(exist_ok=True)
        (c_dir / "t1.jsonl").write_text(
            "\n".join([
                json.dumps({"type": "init", "model": "claude-haiku-5-5"}),
                json.dumps({"role": "assistant", "content": [{"tool_use": "Bash", "input": {"command": "pytest && flake8"}}]}),
                json.dumps({"role": "user", "content": [{"tool_result": "Exit code 127\nflake8: not found", "is_error": True}]}),
                json.dumps({"type": "result", "is_error": False, "num_turns": 2, "total_cost_usd": 0.008}),
            ]) + "\n",
            encoding="utf-8",
        )
        (f_dir / "t1.jsonl").write_text(
            "\n".join([
                json.dumps({"type": "init", "model": "claude-sonnet-5-5"}),
                json.dumps({"role": "assistant", "content": [{"tool_use": "Bash", "input": {"command": "pytest"}}]}),
                json.dumps({"role": "user", "content": [{"tool_result": "1 passed", "is_error": False}]}),
                json.dumps({"type": "result", "is_error": False, "num_turns": 2, "total_cost_usd": 0.052}),
            ]) + "\n",
            encoding="utf-8",
        )
        pm31 = build_paired_manifest_from_trace_dirs(c_dir, f_dir)
        pr31 = evaluate_paired_manifest(pm31)["pairs"][0]
        check(
            "31_paired_raw_trace_dir_oracle_vs_no_oracle",
            pr31["oracle_verified_cascade"]["passed"] == 1
            and pr31["no_oracle_exit_cascade"]["silent_wrong_patch_count"] == 1,
            str(pr31),
        )

        # 32. Symlink / NTFS junction trace path rejected fail-closed with rc=2 (PATH_ESCAPE)
        out32 = Path(tmpdir) / "out32"
        out32.mkdir(exist_ok=True)
        (out32 / "ok.jsonl").write_text(p_cx.read_text(encoding="utf-8"), encoding="utf-8")
        link32 = Path(tmpdir) / "in32" / "junc32"
        link32.parent.mkdir(parents=True, exist_ok=True)
        linked32 = False
        if os.name == "nt":
            linked32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(link32), str(out32)], capture_output=True).returncode == 0
        else:
            os.symlink(str(out32), str(link32), target_is_directory=True)
            linked32 = True
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc32 = main(["simulate", str(link32 / "ok.jsonl"), "--json"]) if linked32 else 2
        if os.name == "nt" and link32.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(link32)], capture_output=True)
        check("32_symlink_or_junction_rejected_rc2", linked32 and rc32 == 2, f"linked={linked32}, rc32={rc32}")

    total = 32
    passed = total - len(failures)
    if as_json:
        print(
            json.dumps(
                {
                    "ok": len(failures) == 0,
                    "selftest": {
                        "passed": passed,
                        "total": total,
                        "all_passed": len(failures) == 0,
                        "failures": failures,
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not failures else 1
    if failures:
        for item in failures:
            print(item, file=sys.stderr)
        print(f"SELFTEST FAILED: {passed}/{total} passed", file=sys.stderr)
        return 1
    print(f"SELFTEST PASS: {passed}/{total} checks passed (assert-free, -O safe)")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline simulator for coding-agent model routing vs cascading."
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Run built-in assert-free regression test suite.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    sub = parser.add_subparsers(dest="cmd")

    p_sim = sub.add_parser("simulate", help="Simulate strategies on a JSONL trace file.")
    p_sim.add_argument("trace_jsonl", type=Path, help="Path to multi-step task trace JSONL.")
    p_sim.add_argument("--ttl-sec", type=float, default=300.0, help="Prompt cache TTL in seconds.")
    p_sim.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Emit full JSON report.")

    p_demo = sub.add_parser(
        "demo-synthetic",
        help="Run 4 canonical synthetic scenarios (healthy routing, cache thrash, high-escalation cascade, weak-planner rework).",
    )
    p_demo.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Emit JSON output.")

    p_paired = sub.add_parser(
        "replay-paired",
        help="Replay Always-Frontier, Oracle-Verified Cascade, and No-Oracle Cascade on real paired public trajectories.",
    )
    p_paired.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_PAIRED_MANIFEST,
        help="Path to paired_manifest.json (defaults to bundled 40-instance SWE-bench Verified corpus).",
    )
    p_paired.add_argument(
        "--cheap-jsonl",
        type=Path,
        default=None,
        help="Optional docs/22 run_ab_eval.py exported cheap-arm JSONL (pairs with --frontier-jsonl).",
    )
    p_paired.add_argument(
        "--frontier-jsonl",
        type=Path,
        default=None,
        help="Optional docs/22 run_ab_eval.py exported frontier-arm JSONL (pairs with --cheap-jsonl).",
    )
    p_paired.add_argument(
        "--cheap-traces-dir",
        type=Path,
        default=None,
        help="Directory of raw Claude Code / Codex CLI cheap-arm *.jsonl transcripts (pairs with --frontier-traces-dir).",
    )
    p_paired.add_argument(
        "--frontier-traces-dir",
        type=Path,
        default=None,
        help="Directory of raw Claude Code / Codex CLI frontier-arm *.jsonl transcripts (pairs with --cheap-traces-dir).",
    )
    p_paired.add_argument(
        "--pair-label",
        type=str,
        default=None,
        help="Optional label when using paired JSONL or raw trace directories.",
    )
    p_paired.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Emit JSON output.")

    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "json", False))

    if args.selftest:
        return run_selftest(as_json=as_json)

    if args.cmd == "simulate":
        try:
            steps = parse_trace_jsonl(args.trace_jsonl)
        except PathEscapeError as exc:
            if as_json:
                print(json.dumps({"ok": False, "error_code": "PATH_ESCAPE", "error": str(exc)}, indent=2, ensure_ascii=False))
            else:
                print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        except (FileNotFoundError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        res = evaluate_trace(steps, cache_ttl_sec=args.ttl_sec)
        if as_json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(format_report_text(args.trace_jsonl.name, res))
        return 0

    if args.cmd == "demo-synthetic":
        scenarios = build_synthetic_scenarios()
        all_results = {name: evaluate_trace(steps) for name, steps in scenarios.items()}
        if as_json:
            print(json.dumps(all_results, indent=2, ensure_ascii=False))
        else:
            for name, res in all_results.items():
                print(format_report_text(name, res))
                print()
        return 0

    if args.cmd == "replay-paired":
        try:
            if (args.cheap_jsonl is None) != (args.frontier_jsonl is None):
                raise ValueError("Specify both --cheap-jsonl and --frontier-jsonl together")
            if (args.cheap_traces_dir is None) != (args.frontier_traces_dir is None):
                raise ValueError("Specify both --cheap-traces-dir and --frontier-traces-dir together")
            if args.cheap_traces_dir is not None and args.frontier_traces_dir is not None:
                manifest = build_paired_manifest_from_trace_dirs(
                    args.cheap_traces_dir,
                    args.frontier_traces_dir,
                    label=args.pair_label,
                )
            elif args.cheap_jsonl is not None and args.frontier_jsonl is not None:
                manifest = build_paired_manifest_from_ab_jsonl(
                    args.cheap_jsonl,
                    args.frontier_jsonl,
                    label=args.pair_label,
                )
            else:
                manifest = parse_paired_manifest(args.manifest)
        except PathEscapeError as exc:
            if as_json:
                print(json.dumps({"ok": False, "error_code": "PATH_ESCAPE", "error": str(exc)}, indent=2, ensure_ascii=False))
            else:
                print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        except (FileNotFoundError, ValueError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        rep = evaluate_paired_manifest(manifest)
        if as_json:
            print(json.dumps(rep, indent=2, ensure_ascii=False))
        else:
            print(format_paired_report_text(rep))
        return 0

    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
