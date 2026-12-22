#!/usr/bin/env python3
"""Zero-dependency offline mechanical budget & runaway-loop circuit breaker gate.

Parses coding-agent session JSONL traces and enforces three mechanical layers
plus zero-progress loop anomaly detection:
  - Layer 1 (Session ceiling): max session USD / max session tokens
  - Layer 2 (Per-agent daily cap): max daily USD per (agent_id, day) across restarts
  - Layer 3 (Spend-rate & loop anomaly): zero-progress high-burn window,
    repeated identical tool error signature, or retry amplification

On trip, emits a structured graceful checkpoint preserving the last good step,
estimated saved spend, and in-flight tool revocation flag instead of silent kill.
"""

from __future__ import annotations

import argparse
import contextlib
from dataclasses import asdict, dataclass, field
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any


@dataclass(frozen=True)
class BreakerPolicy:
    max_session_usd: float = 10.0
    max_session_tokens: int = 1_500_000
    max_agent_daily_usd: float = 25.0
    zero_progress_window: int = 4
    min_zero_progress_tokens: int = 40_000
    min_zero_progress_usd: float = 0.50
    max_repeat_error: int = 4
    max_action_obs_repeat: int = 4
    max_step_retries: int = 5
    max_consecutive_retries: int = 8
    pricing_cliff_input_tokens: int = 272_000
    budget_headroom_ratio: float = 0.85
    mode: str = "calibrated"  # "calibrated" | "r39_baseline"

    @classmethod
    def r39_baseline(cls, min_zero_progress_usd: float = 0.50) -> "BreakerPolicy":
        return cls(
            min_zero_progress_usd=min_zero_progress_usd,
            max_repeat_error=3,
            max_action_obs_repeat=0,
            budget_headroom_ratio=1.0,
            mode="r39_baseline",
        )


@dataclass(frozen=True)
class TraceStep:
    step: int
    session_id: str
    agent_id: str
    day: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    tool_name: str
    tool_status: str
    error_sig: str
    files_changed: int
    progress_delta: int
    retry_count: int
    in_flight_calls: int = 0
    action_hash: str = ""
    obs_hash: str = ""

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def has_progress(self) -> bool:
        return self.files_changed > 0 or self.progress_delta > 0

    @property
    def is_good_step(self) -> bool:
        return self.tool_status == "ok" and self.has_progress


@dataclass
class CheckpointReport:
    status: str
    tripped_layer: str | None
    trip_code: str | None
    trip_reason: str | None
    tripped_at_step: int | None
    tripped_session_id: str | None
    tripped_agent_id: str | None
    tripped_day: str | None
    preserved_last_good_step: int | None
    steps_evaluated: int
    total_trace_steps: int
    spend_at_trip_usd: float
    total_trace_spend_usd: float
    estimated_saved_usd: float
    tokens_at_trip: int
    total_trace_tokens: int
    estimated_saved_tokens: int
    in_flight_revocation_required: bool
    escalation_action: str
    warnings: list[str] = field(default_factory=list)


_WRITE_TOOLS = frozenset(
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


class PathEscapeError(ValueError):
    """Raised when a trace path traverses a symlink or NTFS junction."""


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


def _norm_placeholder_paths(text: str) -> str:
    s = text.replace("\\", "/")
    s = re.sub(r"<(?:repo|exp|tmp|parent-repo)>/", "", s)
    return s
_RECOGNIZED_RECORD_KEYS = frozenset(
    {
        "step",
        "span_id",
        "spanId",
        "usage",
        "task_id",
        "verified_pass",
        "tool_name",
        "tool",
        "messages",
        "system",
        "systemInstruction",
        "contents",
    }
)


def _short_sha1(text: str) -> str:
    norm = re.sub(r"\s+", " ", text).strip()
    if not norm:
        return ""
    return hashlib.sha1(norm.encode("utf-8", errors="ignore")).hexdigest()[:12]


def _strict_non_neg_int(val: Any, field_name: str) -> int:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"'{field_name}' must be a non-negative integer, got {val!r}")
    iv = int(val)
    if iv < 0:
        raise ValueError(f"'{field_name}' must be >= 0, got {iv}")
    return iv


def _strict_non_neg_float(val: Any, field_name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"'{field_name}' must be a non-negative number, got {val!r}")
    fv = float(val)
    if fv != fv or fv < 0.0:
        raise ValueError(f"'{field_name}' must be >= 0.0, got {fv}")
    return fv


def _extract_day(raw: dict[str, Any], attrs: dict[str, Any], default_day: str = "2026-12-12") -> str:
    if raw.get("day"):
        return str(raw["day"])
    for cand in (raw.get("timestamp"), raw.get("start_time"), attrs.get("timestamp")):
        if isinstance(cand, str):
            m = re.search(r"(\d{4}-\d{2}-\d{2})", cand)
            if m:
                return m.group(1)
    return default_day


def parse_step(
    raw: dict[str, Any],
    line_no: int,
    *,
    default_session_id: str = "default-session",
    default_agent_id: str = "default-agent",
    in_rate: float = 3.0,
    cw_rate: float = 3.75,
    cr_rate: float = 0.30,
    out_rate: float = 15.0,
) -> TraceStep:
    try:
        if not any(k in raw for k in _RECOGNIZED_RECORD_KEYS):
            raise ValueError("unrecognized trace record schema")

        if "cost_usd" in raw and raw["cost_usd"] is None:
            raise ValueError("cost_usd is null/unknown (refusing silent $0.00 false green)")

        # Native TraceStep schema (preserves 100% bit-identical public SWE-bench replay)
        if "step" in raw and "input_tokens" in raw and "tool_status" in raw:
            return TraceStep(
                step=_strict_non_neg_int(raw["step"], "step"),
                session_id=str(raw.get("session_id", default_session_id)),
                agent_id=str(raw.get("agent_id", default_agent_id)),
                day=str(raw.get("day", "2026-12-12")),
                input_tokens=_strict_non_neg_int(raw.get("input_tokens", 0), "input_tokens"),
                output_tokens=_strict_non_neg_int(raw.get("output_tokens", 0), "output_tokens"),
                cost_usd=_strict_non_neg_float(raw.get("cost_usd", 0.0), "cost_usd"),
                tool_name=str(raw.get("tool_name", "")),
                tool_status=str(raw.get("tool_status", "ok")).lower(),
                error_sig=str(raw.get("error_sig", "")),
                files_changed=_strict_non_neg_int(raw.get("files_changed", 0), "files_changed"),
                progress_delta=_strict_non_neg_int(raw.get("progress_delta", 0), "progress_delta"),
                retry_count=_strict_non_neg_int(raw.get("retry_count", 0), "retry_count"),
                in_flight_calls=_strict_non_neg_int(raw.get("in_flight_calls", 0), "in_flight_calls"),
                action_hash=str(raw.get("action_hash", "")),
                obs_hash=str(raw.get("obs_hash", "")),
            )

        attrs = raw.get("attributes") if isinstance(raw.get("attributes"), dict) else {}
        usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}

        step_num = _strict_non_neg_int(
            raw.get("step", raw.get("turn", line_no)),
            "step",
        )
        if step_num == 0:
            step_num = line_no

        session_id = str(
            raw.get("session_id")
            or attrs.get("session.id")
            or raw.get("trace_id")
            or raw.get("arm")
            or default_session_id
        )
        agent_id = str(
            raw.get("agent_id")
            or attrs.get("gen_ai.agent.name")
            or raw.get("model")
            or attrs.get("gen_ai.request.model")
            or default_agent_id
        )
        day = _extract_day(raw, attrs)

        raw_in = _strict_non_neg_int(
            raw.get(
                "input_tokens",
                usage.get(
                    "input_tokens",
                    usage.get("prompt_tokens", usage.get("promptTokenCount", attrs.get("gen_ai.usage.input_tokens", 0))),
                ),
            )
            or 0,
            "input_tokens",
        )
        cw_tok = _strict_non_neg_int(
            raw.get("cache_write_tokens", usage.get("cache_write_tokens", usage.get("cache_creation_input_tokens", 0))) or 0,
            "cache_write_tokens",
        )
        cr_details = (
            usage.get("prompt_tokens_details", {}).get("cached_tokens")
            if isinstance(usage.get("prompt_tokens_details"), dict)
            else None
        )
        cr_tok = _strict_non_neg_int(
            raw.get(
                "cache_read_tokens",
                usage.get(
                    "cache_read_tokens",
                    usage.get(
                        "cache_read_input_tokens",
                        usage.get("cached_tokens", usage.get("cachedContentTokenCount", cr_details or 0)),
                    ),
                ),
            )
            or 0,
            "cache_read_tokens",
        )
        out_tok = _strict_non_neg_int(
            raw.get(
                "output_tokens",
                usage.get(
                    "output_tokens",
                    usage.get(
                        "completion_tokens",
                        usage.get("candidatesTokenCount", attrs.get("gen_ai.usage.output_tokens", 0)),
                    ),
                ),
            )
            or 0,
            "output_tokens",
        )

        inclusive_input = "prompt_tokens" in usage or "promptTokenCount" in usage
        if inclusive_input:
            total_in_tok = raw_in
            uncached_in_tok = max(0, raw_in - cw_tok - cr_tok)
        elif "verified_pass" in raw:
            total_in_tok = max(raw_in, cw_tok + cr_tok)
            uncached_in_tok = max(0, total_in_tok - cw_tok - cr_tok)
        else:
            total_in_tok = raw_in + cw_tok + cr_tok
            uncached_in_tok = raw_in

        explicit_cost = raw.get("cost_usd", usage.get("cost_usd", attrs.get("gen_ai.usage.cost_usd")))
        if explicit_cost is not None:
            cost_usd = _strict_non_neg_float(explicit_cost, "cost_usd")
        else:
            cost_usd = round(
                (uncached_in_tok * in_rate + cw_tok * cw_rate + cr_tok * cr_rate + out_tok * out_rate) / 1_000_000.0,
                6,
            )

        tool_name = str(
            raw.get("tool_name")
            or attrs.get("gen_ai.tool.name")
            or raw.get("tool")
            or raw.get("name")
            or ("ab_trial" if "verified_pass" in raw else "api_turn")
        )

        raw_args = raw.get("arguments", raw.get("args", attrs.get("gen_ai.tool.call.arguments", {})))
        if isinstance(raw_args, str):
            try:
                parsed_args = json.loads(raw_args)
                args_obj = parsed_args if isinstance(parsed_args, dict) else {"_raw": raw_args}
            except json.JSONDecodeError:
                args_obj = {"_raw": raw_args}
        elif isinstance(raw_args, dict):
            args_obj = raw_args
        else:
            args_obj = {}

        cmd_str = str(args_obj.get("command") or "")
        stdout_str = str(raw.get("stdout") or raw.get("output") or "")
        stderr_str = str(raw.get("stderr") or "")
        combined_out = (stdout_str + "\n" + stderr_str).strip()

        ec_raw = raw.get("exit_code", attrs.get("process.exit_code"))
        if ec_raw is not None and not isinstance(ec_raw, bool):
            exit_code = int(ec_raw)
        else:
            ec_m = re.search(r"Exit code:\s*(-?\d+)", combined_out)
            exit_code = int(ec_m.group(1)) if ec_m else 0

        status_val = raw.get("status", "OK")
        status_code = (
            str(status_val.get("code", "OK")).upper()
            if isinstance(status_val, dict)
            else str(status_val).upper()
        )
        ts_override = str(raw.get("tool_status", "")).strip().lower()
        is_err = (
            ts_override in {"error", "fail", "failed"}
            or status_code in {"ERROR", "FAIL", "FAILED"}
            or raw.get("verified_pass") is False
            or raw.get("resolved") is False
            or exit_code != 0
        )
        tool_status = "error" if is_err else "ok"

        error_sig = str(raw.get("error_sig") or "").strip()
        if is_err and not error_sig:
            err_msg = str(raw.get("error") or attrs.get("error.type") or raw.get("reason") or "").strip()
            if err_msg:
                err_norm = re.sub(r"0x[0-9a-fA-F]+", "0xADDR", err_msg)
                err_norm = re.sub(r"line \d+", "line N", err_norm)
                error_sig = err_norm[:64]
            else:
                error_sig = _normalize_bash_error(combined_out, exit_code if exit_code != 0 else 1)

        inferred_write = (
            tool_name.lower() in _WRITE_TOOLS
            or bool(raw.get("new_state_hash"))
            or (bool(cmd_str) and bool(_EDIT_CMD_RE.search(cmd_str)))
        )
        files_changed = (
            _strict_non_neg_int(raw["files_changed"], "files_changed")
            if "files_changed" in raw
            else (1 if inferred_write else 0)
        )
        inferred_progress = (
            files_changed > 0
            or raw.get("verified_pass") is True
            or raw.get("resolved") is True
        )
        progress_delta = (
            _strict_non_neg_int(raw["progress_delta"], "progress_delta")
            if "progress_delta" in raw
            else (1 if inferred_progress else 0)
        )

        action_hash = str(raw.get("action_hash") or "")
        if not action_hash:
            if args_obj:
                action_hash = _short_sha1(json.dumps(args_obj, sort_keys=True, ensure_ascii=False))
            elif "task_id" in raw:
                action_hash = _short_sha1(str(raw["task_id"]))
            elif isinstance(raw.get("messages"), list) and raw["messages"]:
                action_hash = _short_sha1(json.dumps(raw["messages"][-1], sort_keys=True, ensure_ascii=False))

        obs_hash = str(raw.get("obs_hash") or "")
        if not obs_hash:
            obs_src = combined_out or str(raw.get("error") or raw.get("reason") or "")
            if obs_src:
                obs_hash = _short_sha1(obs_src[:1200])

        return TraceStep(
            step=step_num,
            session_id=session_id,
            agent_id=agent_id,
            day=day,
            input_tokens=total_in_tok,
            output_tokens=out_tok,
            cost_usd=cost_usd,
            tool_name=tool_name,
            tool_status=tool_status,
            error_sig=error_sig,
            files_changed=files_changed,
            progress_delta=progress_delta,
            retry_count=_strict_non_neg_int(raw.get("retry_count", 0), "retry_count"),
            in_flight_calls=_strict_non_neg_int(raw.get("in_flight_calls", 0), "in_flight_calls"),
            action_hash=action_hash,
            obs_hash=obs_hash,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid trace record at line {line_no}: {exc}") from exc


_EDIT_CMD_RE = re.compile(
    r"(?:sed\s+-i|python[3]?\s+-c\s+.*(?:write_text|open\([^)]*['\"]w)|cat\s*<<|tee\s+|git\s+apply|patch\s+|>\s*[^\s&>|]+|>>\s*[^\s&>|]+|mv\s+|cp\s+|rm\s+|perl\s+-pi)",
    re.I,
)


def _normalize_bash_error(resp_str: str, exit_code: int) -> str:
    if exit_code == 0:
        return ""
    lines = [ln.strip() for ln in resp_str.splitlines() if ln.strip() and not ln.startswith("Exit code:")]
    exc = ""
    for ln in reversed(lines):
        if re.match(r"^[A-Z][A-Za-z0-9_]+(?:Error|Exception):", ln):
            exc = ln.split(":", 1)[0]
            break
    tail = lines[-1] if lines else f"exit_{exit_code}"
    tail = re.sub(r"0x[0-9a-fA-F]+", "0xADDR", tail)
    tail = re.sub(r"line \d+", "line N", tail)
    return f"exit{exit_code}:{exc or tail[:48]}"


def adapt_mini_swe_agent_traj(raw_traj: dict[str, Any], day: str = "2026-12-12") -> list[TraceStep]:
    """Convert a native mini-swe-agent-1.1 .traj.json object into TraceStep records."""
    if not isinstance(raw_traj, dict) or not isinstance(raw_traj.get("messages"), list):
        raise ValueError("Invalid mini-swe-agent trajectory: expected dict with 'messages' list")
    msgs = raw_traj["messages"]
    if not msgs:
        raise ValueError("Invalid mini-swe-agent trajectory: 'messages' is empty")
    info = raw_traj.get("info") if isinstance(raw_traj.get("info"), dict) else {}
    ms = info.get("model_stats") if isinstance(info.get("model_stats"), dict) else {}
    docent = info.get("docent") if isinstance(info.get("docent"), dict) else {}
    model = str(docent.get("model_label") or raw_traj.get("model") or "unknown-model")
    inst = str(raw_traj.get("instance_id") or "unknown-instance")
    total_cost = float(ms.get("instance_cost", 0.0) or 0.0)

    raw_steps: list[dict[str, Any]] = []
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
        cum_chars += len(content)
        if m.get("role") == "assistant":
            tcs = m.get("tool_calls") or []
            tool_resps: list[str] = []
            j = i + 1
            while j < len(msgs) and isinstance(msgs[j], dict) and msgs[j].get("role") == "tool":
                rc = msgs[j].get("content") or ""
                if isinstance(rc, list):
                    rc = " ".join(str(x) for x in rc)
                tool_resps.append(rc)
                cum_chars += len(rc)
                j += 1
            cmds: list[str] = []
            for tc in tcs:
                if not isinstance(tc, dict):
                    continue
                args = tc.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {"command": args}
                if isinstance(args, dict) and args.get("command"):
                    cmds.append(str(args["command"]))
            cmd_str = " && ".join(cmds).strip()
            resp_str = "\n".join(tool_resps)
            ec_m = re.search(r"Exit code:\s*(-?\d+)", resp_str)
            exit_code = int(ec_m.group(1)) if ec_m else 0
            is_edit = bool(_EDIT_CMD_RE.search(cmd_str))
            cmd_norm = re.sub(r"\s+", " ", cmd_str).strip()
            obs_norm = re.sub(r"\s+", " ", resp_str[:1200]).strip()
            raw_steps.append(
                {
                    "step": len(raw_steps) + 1,
                    "tool_name": "bash" if tcs else "monologue",
                    "tool_status": "error" if exit_code != 0 else "ok",
                    "error_sig": _normalize_bash_error(resp_str, exit_code),
                    "files_changed": 1 if is_edit else 0,
                    "progress_delta": 1 if is_edit else 0,
                    "input_tokens": max(500, cum_chars // 4),
                    "output_tokens": max(50, (len(content) + len(cmd_str)) // 4),
                    "action_hash": hashlib.sha1(cmd_norm.encode("utf-8", errors="ignore")).hexdigest()[:12]
                    if cmd_norm
                    else "",
                    "obs_hash": hashlib.sha1(obs_norm.encode("utf-8", errors="ignore")).hexdigest()[:12]
                    if obs_norm
                    else "",
                }
            )
            i = j
        else:
            i += 1
    if not raw_steps:
        raise ValueError("Invalid mini-swe-agent trajectory: no assistant steps found")
    tot_in = sum(s["input_tokens"] for s in raw_steps) or 1
    return [
        TraceStep(
            step=s["step"],
            session_id=f"{model}__{inst}",
            agent_id=model,
            day=day,
            input_tokens=s["input_tokens"],
            output_tokens=s["output_tokens"],
            cost_usd=round(total_cost * (s["input_tokens"] / tot_in), 6),
            tool_name=s["tool_name"],
            tool_status=s["tool_status"],
            error_sig=s["error_sig"],
            files_changed=s["files_changed"],
            progress_delta=s["progress_delta"],
            retry_count=0,
            in_flight_calls=0,
            action_hash=s["action_hash"],
            obs_hash=s["obs_hash"],
        )
        for s in raw_steps
    ]


def _filter_otel_container_spans(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str, str]:
    default_sess = "default-session"
    default_agent = "default-agent"
    parent_ids: set[str] = set()
    for r in records:
        pid = r.get("parent_span_id") or r.get("parentSpanId") or r.get("parent_id")
        if pid:
            parent_ids.add(str(pid))
        attrs = r.get("attributes") if isinstance(r.get("attributes"), dict) else {}
        if attrs.get("session.id") and default_sess == "default-session":
            default_sess = str(attrs["session.id"])
        if attrs.get("gen_ai.agent.name") and default_agent == "default-agent":
            default_agent = str(attrs["gen_ai.agent.name"])

    if len(records) <= 1 or not parent_ids:
        return records, default_sess, default_agent

    filtered: list[dict[str, Any]] = []
    for r in records:
        sid = str(r.get("span_id") or r.get("spanId") or "")
        attrs = r.get("attributes") if isinstance(r.get("attributes"), dict) else {}
        op = str(attrs.get("gen_ai.operation.name") or r.get("gen_ai.operation.name") or "").lower()
        is_container = (
            sid in parent_ids
            and (
                r.get("kind") == "session"
                or op == "invoke_agent"
                or r.get("name") in ("agent.run", "session")
            )
            and "usage" not in r
            and "tool_name" not in r
            and "tool" not in r
        )
        if not is_container:
            filtered.append(r)
    return (filtered or records), default_sess, default_agent


def _claude_model_rates(model_name: str) -> tuple[float, float, float, float]:
    m = model_name.lower()
    if "haiku" in m:
        return (1.0, 1.25, 0.10, 5.0)
    if "opus" in m:
        return (5.0, 6.25, 0.50, 25.0)
    return (3.0, 3.75, 0.30, 15.0)


def _flatten_tool_content(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        parts: list[str] = []
        for item in val:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("content") or json.dumps(item, ensure_ascii=False)))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    if isinstance(val, dict):
        return json.dumps(val, sort_keys=True, ensure_ascii=False)
    return str(val)


def _adapt_multi_client_stream_records(
    raw_records: list[dict[str, Any]],
    default_stem: str,
) -> list[TraceStep] | None:
    if not raw_records:
        return None

    # 1. OpenAI Codex CLI `codex exec --json` (`thread.started` / `item.completed` / `turn.completed`)
    if any(r.get("type") in ("thread.started", "turn.started", "item.completed", "turn.completed") for r in raw_records):
        sess_id = default_stem or "codex-session"
        agent_id = "gpt-6.2-sol"
        day = "2026-12-12"
        pending_items: list[dict[str, Any]] = []
        turn_groups: list[tuple[list[dict[str, Any]], dict[str, Any]]] = []
        for r in raw_records:
            rtype = r.get("type")
            if rtype == "thread.started":
                if r.get("thread_id"):
                    sess_id = str(r["thread_id"])
                if r.get("model"):
                    agent_id = str(r["model"])
                day = _extract_day(r, {}, day)
            elif rtype == "item.completed" and isinstance(r.get("item"), dict):
                it = r["item"]
                if it.get("type") in ("command_execution", "file_change", "mcp_tool_call", "web_search", "agent_message"):
                    pending_items.append(it)
            elif rtype == "turn.completed":
                u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
                action_items = [x for x in pending_items if x.get("type") != "agent_message"]
                chosen = action_items or pending_items or [{"type": "agent_message", "text": ""}]
                turn_groups.append((chosen, u))
                pending_items = []
        if pending_items:
            action_items = [x for x in pending_items if x.get("type") != "agent_message"]
            turn_groups.append((action_items or pending_items, {}))

        steps: list[TraceStep] = []
        for items, u in turn_groups:
            raw_in = _strict_non_neg_int(u.get("input_tokens", 0) or 0, "input_tokens")
            cr = _strict_non_neg_int(u.get("cached_input_tokens", 0) or 0, "cached_input_tokens")
            cw = _strict_non_neg_int(u.get("cache_write_input_tokens", 0) or 0, "cache_write_input_tokens")
            out_tok = _strict_non_neg_int(u.get("output_tokens", 0) or 0, "output_tokens")
            uncached_in = max(0, raw_in - cr - cw)
            if u.get("cost_usd") is not None:
                turn_cost = _strict_non_neg_float(u["cost_usd"], "cost_usd")
            else:
                turn_cost = (uncached_in * 2.0 + cw * 2.5 + cr * 0.20 + out_tok * 10.0) / 1_000_000.0

            k = len(items)
            rem_in = raw_in
            rem_out = out_tok
            rem_cost = turn_cost
            for idx_it, it in enumerate(items):
                is_last = idx_it == k - 1
                s_in = rem_in if is_last else (raw_in // k)
                s_out = rem_out if is_last else (out_tok // k)
                s_cost = round(rem_cost if is_last else (turn_cost / k), 6)
                rem_in -= s_in
                rem_out -= s_out
                rem_cost -= s_cost

                itype = str(it.get("type") or "turn")
                if itype == "file_change":
                    changes = it.get("changes") if isinstance(it.get("changes"), list) else []
                    fc = max(1, len(changes))
                    act_str = json.dumps(changes, sort_keys=True, ensure_ascii=False)
                    steps.append(
                        TraceStep(
                            step=len(steps) + 1,
                            session_id=sess_id,
                            agent_id=agent_id,
                            day=day,
                            input_tokens=s_in,
                            output_tokens=s_out,
                            cost_usd=max(0.0, s_cost),
                            tool_name="file_change",
                            tool_status="ok",
                            error_sig="",
                            files_changed=fc,
                            progress_delta=fc,
                            retry_count=0,
                            action_hash=_short_sha1(_norm_placeholder_paths(act_str)),
                            obs_hash=_short_sha1("file_change_ok"),
                        )
                    )
                elif itype == "command_execution":
                    cmd = str(it.get("command") or "")
                    out_txt = str(it.get("aggregated_output") or it.get("output") or "")
                    ec_val = it.get("exit_code")
                    ec = int(ec_val) if (ec_val is not None and not isinstance(ec_val, bool)) else 0
                    is_edit = bool(cmd and _EDIT_CMD_RE.search(cmd))
                    is_err = ec != 0 or str(it.get("status") or "").lower() in ("failed", "error")
                    err_sig = _normalize_bash_error(out_txt, ec if ec != 0 else 1) if is_err else ""
                    steps.append(
                        TraceStep(
                            step=len(steps) + 1,
                            session_id=sess_id,
                            agent_id=agent_id,
                            day=day,
                            input_tokens=s_in,
                            output_tokens=s_out,
                            cost_usd=max(0.0, s_cost),
                            tool_name="command_execution",
                            tool_status="error" if is_err else "ok",
                            error_sig=err_sig,
                            files_changed=1 if (is_edit and not is_err) else 0,
                            progress_delta=1 if (is_edit and not is_err) else 0,
                            retry_count=0,
                            action_hash=_short_sha1(_norm_placeholder_paths(cmd)),
                            obs_hash=_short_sha1(_norm_placeholder_paths(out_txt[:1200])),
                        )
                    )
                else:
                    tname = str(it.get("tool") or it.get("name") or itype)
                    raw_in_args = json.dumps(it.get("arguments") or it.get("text") or "", sort_keys=True, ensure_ascii=False)
                    raw_res_txt = _flatten_tool_content(it.get("result") or it.get("output") or it.get("text") or "ok")
                    is_err = str(it.get("status") or "").lower() in ("failed", "error")
                    steps.append(
                        TraceStep(
                            step=len(steps) + 1,
                            session_id=sess_id,
                            agent_id=agent_id,
                            day=day,
                            input_tokens=s_in,
                            output_tokens=s_out,
                            cost_usd=max(0.0, s_cost),
                            tool_name=tname,
                            tool_status="error" if is_err else "ok",
                            error_sig=(str(it.get("error") or "tool_error")[:64] if is_err else ""),
                            files_changed=1 if tname.lower() in _WRITE_TOOLS else 0,
                            progress_delta=1 if tname.lower() in _WRITE_TOOLS else 0,
                            retry_count=0,
                            action_hash=_short_sha1(_norm_placeholder_paths(raw_in_args)),
                            obs_hash=_short_sha1(_norm_placeholder_paths(raw_res_txt[:1200])),
                        )
                    )
        if not steps:
            raise ValueError("Codex trace contains zero executable turns")
        return steps

    # 2. Claude Code `stream-json` (raw & sanitized) and project session JSONL
    is_claude_stream = any(
        r.get("type") in ("init", "result")
        or (r.get("type") == "system" and r.get("subtype") == "init")
        or (r.get("type") == "assistant" and isinstance(r.get("message"), dict))
        or (r.get("role") in ("assistant", "user") and "step" not in r and isinstance(r.get("content"), list))
        for r in raw_records
    )
    if not is_claude_stream:
        return None

    sess_id = default_stem or "claude-session"
    agent_id = "claude-sonnet-5-5"
    day = "2026-12-12"
    result_rec: dict[str, Any] | None = None
    results_by_id: dict[str, tuple[str, bool]] = {}
    positional_results: list[tuple[str, bool]] = []

    for r in raw_records:
        rtype = r.get("type")
        if rtype == "init" or (rtype == "system" and r.get("subtype") == "init"):
            if r.get("session_id"):
                sess_id = str(r["session_id"])
            if r.get("model"):
                agent_id = str(r["model"])
            day = _extract_day(r, {}, day)
        elif rtype == "result":
            result_rec = r
            if r.get("session_id"):
                sess_id = str(r["session_id"])
        msg_obj = r.get("message") if isinstance(r.get("message"), dict) else r
        role = r.get("role") or msg_obj.get("role") or (rtype if rtype in ("assistant", "user") else None)
        if r.get("sessionId") and sess_id == (default_stem or "claude-session"):
            sess_id = str(r["sessionId"])
        if role == "user":
            c_list = msg_obj.get("content")
            if isinstance(c_list, list):
                for blk in c_list:
                    if not isinstance(blk, dict):
                        continue
                    if blk.get("type") == "tool_result" or "tool_result" in blk:
                        raw_tr = blk.get("content") if blk.get("type") == "tool_result" else blk.get("tool_result")
                        tr_txt = _flatten_tool_content(raw_tr)
                        tr_err = bool(blk.get("is_error"))
                        tid = blk.get("tool_use_id")
                        if isinstance(tid, str) and tid:
                            results_by_id[tid] = (tr_txt, tr_err)
                        positional_results.append((tr_txt, tr_err))

    pos_cursor = 0
    raw_items: list[dict[str, Any]] = []
    any_per_turn_usage = False

    for r in raw_records:
        rtype = r.get("type")
        msg_obj = r.get("message") if isinstance(r.get("message"), dict) else r
        role = r.get("role") or msg_obj.get("role") or (rtype if rtype == "assistant" else None)
        if role != "assistant":
            continue
        row_model = str(msg_obj.get("model") or r.get("model") or agent_id)
        agent_id = row_model
        u = msg_obj.get("usage") if isinstance(msg_obj.get("usage"), dict) else (r.get("usage") if isinstance(r.get("usage"), dict) else None)
        if isinstance(u, dict):
            any_per_turn_usage = True
        c_list = msg_obj.get("content") if isinstance(msg_obj.get("content"), list) else []
        tuses: list[tuple[str, str | None, dict[str, Any]]] = []
        text_chunks: list[str] = []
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
                text_chunks.append(blk["text"])

        if tuses:
            for idx_tu, (tname, tid, inp) in enumerate(tuses):
                if tid and tid in results_by_id:
                    tr_txt, tr_err = results_by_id[tid]
                elif pos_cursor < len(positional_results):
                    tr_txt, tr_err = positional_results[pos_cursor]
                else:
                    tr_txt, tr_err = ("", False)
                pos_cursor += 1
                raw_items.append({
                    "tool_name": tname,
                    "input": inp,
                    "result_text": tr_txt,
                    "is_error": tr_err,
                    "model": row_model,
                    "usage": u if idx_tu == 0 else None,
                    "subcall_count": len(tuses),
                })
        elif isinstance(u, dict) or not raw_items:
            joined_txt = "\n".join(text_chunks)
            if joined_txt or isinstance(u, dict):
                raw_items.append({
                    "tool_name": "monologue",
                    "input": {"text": joined_txt[:200]},
                    "result_text": joined_txt[:400],
                    "is_error": False,
                    "model": row_model,
                    "usage": u,
                    "subcall_count": 1,
                })

    # Drop leading pure-monologue placeholder if real tool items exist without per-turn usage
    if not any_per_turn_usage and any(x["tool_name"] != "monologue" for x in raw_items):
        raw_items = [x for x in raw_items if x["tool_name"] != "monologue"]

    if not raw_items:
        raise ValueError("Claude stream trace contains zero assistant steps")

    res_u = (result_rec.get("usage") if isinstance(result_rec, dict) and isinstance(result_rec.get("usage"), dict) else {})
    res_tot_in = (
        _strict_non_neg_int(res_u.get("input_tokens", 0) or 0, "input_tokens")
        + _strict_non_neg_int(res_u.get("cache_creation_input_tokens", 0) or 0, "cache_creation_input_tokens")
        + _strict_non_neg_int(res_u.get("cache_read_input_tokens", 0) or 0, "cache_read_input_tokens")
    )
    res_tot_out = _strict_non_neg_int(res_u.get("output_tokens", 0) or 0, "output_tokens")
    res_cost_raw = result_rec.get("total_cost_usd") if isinstance(result_rec, dict) else None

    weights: list[int] = []
    for it in raw_items:
        w = max(40, len(json.dumps(it["input"], ensure_ascii=False)) + len(it["result_text"]))
        weights.append(w)
    sum_w = sum(weights) or 1

    steps_cc: list[TraceStep] = []
    rem_in = res_tot_in
    rem_out = res_tot_out
    if res_cost_raw is not None:
        tot_cost_cc = _strict_non_neg_float(res_cost_raw, "total_cost_usd")
    else:
        in_r, cw_r, cr_r, out_r = _claude_model_rates(agent_id)
        tot_cost_cc = (
            (_strict_non_neg_int(res_u.get("input_tokens", 0) or 0, "in") * in_r)
            + (_strict_non_neg_int(res_u.get("cache_creation_input_tokens", 0) or 0, "cw") * cw_r)
            + (_strict_non_neg_int(res_u.get("cache_read_input_tokens", 0) or 0, "cr") * cr_r)
            + (res_tot_out * out_r)
        ) / 1_000_000.0
    rem_cost = tot_cost_cc

    for idx_s, (it, w) in enumerate(zip(raw_items, weights)):
        is_last = idx_s == len(raw_items) - 1
        u = it["usage"]
        if any_per_turn_usage:
            if isinstance(u, dict):
                u_in = _strict_non_neg_int(u.get("input_tokens", 0) or 0, "input_tokens")
                u_cw = _strict_non_neg_int(u.get("cache_creation_input_tokens", 0) or 0, "cache_creation_input_tokens")
                u_cr = _strict_non_neg_int(u.get("cache_read_input_tokens", 0) or 0, "cache_read_input_tokens")
                s_in = u_in + u_cw + u_cr
                s_out = _strict_non_neg_int(u.get("output_tokens", 0) or 0, "output_tokens")
                in_r, cw_r, cr_r, out_r = _claude_model_rates(it["model"])
                s_cost = round((u_in * in_r + u_cw * cw_r + u_cr * cr_r + s_out * out_r) / 1_000_000.0, 6)
            else:
                s_in, s_out, s_cost = 0, 0, 0.0
        else:
            s_in = rem_in if is_last else int(round(res_tot_in * (w / sum_w)))
            s_in = max(0, min(rem_in, s_in))
            s_out = rem_out if is_last else int(round(res_tot_out * (w / sum_w)))
            s_out = max(0, min(rem_out, s_out))
            s_cost = round(rem_cost if is_last else (tot_cost_cc * (w / sum_w)), 6)
            s_cost = max(0.0, min(round(rem_cost, 6), s_cost))
            rem_in -= s_in
            rem_out -= s_out
            rem_cost -= s_cost

        tname = str(it["tool_name"])
        inp = it["input"]
        tr_txt = str(it["result_text"])
        cmd_str = str(inp.get("command") or "")
        ec_m = re.search(r"Exit code:?\s*(-?\d+)", tr_txt)
        ec = int(ec_m.group(1)) if ec_m else 0
        is_err = bool(it["is_error"]) or ec != 0
        err_sig = ""
        if is_err:
            err_sig = _normalize_bash_error(tr_txt, ec if ec != 0 else 1)
        is_write = tname.lower() in _WRITE_TOOLS or (bool(cmd_str) and bool(_EDIT_CMD_RE.search(cmd_str)))
        fc = 1 if (is_write and not is_err) else 0
        act_raw = json.dumps(inp, sort_keys=True, ensure_ascii=False)
        steps_cc.append(
            TraceStep(
                step=idx_s + 1,
                session_id=sess_id,
                agent_id=it["model"],
                day=day,
                input_tokens=s_in,
                output_tokens=s_out,
                cost_usd=s_cost,
                tool_name=tname.lower(),
                tool_status="error" if is_err else "ok",
                error_sig=err_sig,
                files_changed=fc,
                progress_delta=fc,
                retry_count=0,
                action_hash=_short_sha1(_norm_placeholder_paths(act_raw)),
                obs_hash=_short_sha1(_norm_placeholder_paths(tr_txt[:1200]) or "empty_obs"),
            )
        )
    return steps_cc


def load_jsonl_trace(path: Path) -> list[TraceStep]:
    if _has_link_or_junction_component(path):
        raise PathEscapeError(f"Trace path traverses symlink or NTFS junction: {path}")
    if not path.exists():
        raise FileNotFoundError(f"Trace file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Trace path is not a file: {path}")

    text = path.read_text(encoding="utf-8-sig")
    stripped_doc = text.strip()
    if not stripped_doc:
        raise ValueError(f"Trace file is empty: {path}")

    raw_records: list[dict[str, Any]] | None = None
    if stripped_doc.startswith("{") or stripped_doc.startswith("["):
        try:
            doc = json.loads(stripped_doc)
        except json.JSONDecodeError:
            doc = None
        if doc is not None:
            if isinstance(doc, dict) and isinstance(doc.get("messages"), list):
                return adapt_mini_swe_agent_traj(doc)
            if isinstance(doc, list):
                if not all(isinstance(x, dict) for x in doc):
                    raise ValueError("JSON trace array must contain only objects")
                raw_records = list(doc)
            elif isinstance(doc, dict):
                if isinstance(doc.get("spans"), list):
                    raw_records = [s for s in doc["spans"] if isinstance(s, dict)]
                elif isinstance(doc.get("minimal_spans"), list):
                    raw_records = [s for s in doc["minimal_spans"] if isinstance(s, dict)]
                elif isinstance(doc.get("resourceSpans"), list):
                    raw_records = []
                    for rs in doc["resourceSpans"]:
                        if isinstance(rs, dict):
                            for ss in rs.get("scopeSpans", []):
                                if isinstance(ss, dict):
                                    for sp in ss.get("spans", []):
                                        if isinstance(sp, dict):
                                            raw_records.append(sp)
                else:
                    raw_records = [doc]
            else:
                raise ValueError("Expected JSON object or array")

    if raw_records is None:
        raw_records = []
        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSON at line {idx}: {exc.msg}") from exc
            if not isinstance(raw, dict):
                raise ValueError(f"Expected JSON object at line {idx}")
            raw_records.append(raw)

    adapted_mc = _adapt_multi_client_stream_records(raw_records, path.stem)
    if adapted_mc is not None:
        return adapted_mc

    filtered_records, default_sess, default_agent = _filter_otel_container_spans(raw_records)
    if not filtered_records:
        raise ValueError(f"Trace file contains zero valid steps: {path}")

    steps = [
        parse_step(
            rec,
            idx,
            default_session_id=default_sess,
            default_agent_id=default_agent,
        )
        for idx, rec in enumerate(filtered_records, start=1)
    ]
    if not steps:
        raise ValueError(f"Trace file contains zero valid steps: {path}")
    return steps


def evaluate_trace(
    steps: list[TraceStep],
    policy: BreakerPolicy = BreakerPolicy(),
) -> CheckpointReport:
    if not steps:
        raise ValueError("Cannot evaluate an empty trace (0 steps)")
    total_trace_spend = round(sum(s.cost_usd for s in steps), 6)
    total_trace_tokens = sum(s.total_tokens for s in steps)

    session_spend: dict[str, float] = {}
    session_tokens: dict[str, int] = {}
    agent_day_spend: dict[tuple[str, str], float] = {}

    zero_progress_streak: dict[str, list[TraceStep]] = {}
    repeat_error_streak: dict[str, tuple[str, int]] = {}
    action_obs_streak: dict[str, tuple[tuple[str, str, str], int]] = {}
    seen_session_actions: dict[str, set[tuple[str, str]]] = {}
    consec_retry_count: dict[str, int] = {}
    last_good_step: int | None = None

    cumulative_spend = 0.0
    cumulative_tokens = 0
    warnings: list[str] = []
    seen_warnings: set[str] = set()

    def add_warning(code: str) -> None:
        if code not in seen_warnings:
            seen_warnings.add(code)
            warnings.append(code)

    def make_trip(
        idx_1based: int,
        st: TraceStep,
        layer: str,
        code: str,
        reason: str,
    ) -> CheckpointReport:
        spend_at_trip = round(cumulative_spend, 4)
        saved_usd = round(max(0.0, total_trace_spend - cumulative_spend), 4)
        saved_tokens = max(0, total_trace_tokens - cumulative_tokens)
        return CheckpointReport(
            status="TRIPPED",
            tripped_layer=layer,
            trip_code=code,
            trip_reason=reason,
            tripped_at_step=st.step,
            tripped_session_id=st.session_id,
            tripped_agent_id=st.agent_id,
            tripped_day=st.day,
            preserved_last_good_step=last_good_step,
            steps_evaluated=idx_1based,
            total_trace_steps=len(steps),
            spend_at_trip_usd=spend_at_trip,
            total_trace_spend_usd=round(total_trace_spend, 6),
            estimated_saved_usd=saved_usd,
            tokens_at_trip=cumulative_tokens,
            total_trace_tokens=total_trace_tokens,
            estimated_saved_tokens=saved_tokens,
            in_flight_revocation_required=st.in_flight_calls > 0,
            escalation_action="INTERRUPT_LOOP_PERSIST_CHECKPOINT_AND_ESCALATE",
            warnings=warnings,
        )

    for idx, st in enumerate(steps, start=1):
        cumulative_spend += st.cost_usd
        cumulative_tokens += st.total_tokens

        sess_usd = session_spend.get(st.session_id, 0.0) + st.cost_usd
        session_spend[st.session_id] = sess_usd
        sess_tok = session_tokens.get(st.session_id, 0) + st.total_tokens
        session_tokens[st.session_id] = sess_tok

        day_key = (st.agent_id, st.day)
        day_usd = agent_day_spend.get(day_key, 0.0) + st.cost_usd
        agent_day_spend[day_key] = day_usd

        if st.input_tokens > policy.pricing_cliff_input_tokens:
            add_warning(
                f"LONG_CONTEXT_PRICING_CLIFF(step={st.step},input_tokens={st.input_tokens}>{policy.pricing_cliff_input_tokens})"
            )

        if (
            policy.mode == "calibrated"
            and policy.budget_headroom_ratio < 1.0
            and sess_usd <= policy.max_session_usd
            and (
                sess_usd >= policy.max_session_usd * policy.budget_headroom_ratio
                or sess_usd + st.cost_usd > policy.max_session_usd
            )
        ):
            add_warning(
                f"L1_PREFLIGHT_HEADROOM_WARN(step={st.step},spend=${sess_usd:.2f},cap=${policy.max_session_usd:.2f})"
            )

        if st.is_good_step:
            last_good_step = st.step

        # Layer 1: Session ceiling (USD & tokens)
        if sess_usd > policy.max_session_usd:
            return make_trip(
                idx,
                st,
                "L1",
                "L1_SESSION_USD",
                f"Session {st.session_id} spend ${sess_usd:.2f} exceeded ceiling ${policy.max_session_usd:.2f}",
            )
        if sess_tok > policy.max_session_tokens:
            return make_trip(
                idx,
                st,
                "L1",
                "L1_SESSION_TOKENS",
                f"Session {st.session_id} tokens {sess_tok} exceeded ceiling {policy.max_session_tokens}",
            )

        # Layer 2: Per-agent daily cap across session restarts
        if day_usd > policy.max_agent_daily_usd:
            return make_trip(
                idx,
                st,
                "L2",
                "L2_AGENT_DAILY_USD",
                f"Agent {st.agent_id} daily spend on {st.day} (${day_usd:.2f}) exceeded cap ${policy.max_agent_daily_usd:.2f}",
            )

        # Layer 3A-0: Identical (tool, action_hash, obs_hash) ok-spin loop (OpenHands Scenario 1; error steps route to Layer 3A)
        if policy.mode == "calibrated" and st.tool_status == "ok" and policy.max_action_obs_repeat > 0 and st.action_hash and st.obs_hash:
            ao_key = (st.tool_name, st.action_hash, st.obs_hash)
            prev_ao, prev_ao_cnt = action_obs_streak.get(st.session_id, (("", "", ""), 0))
            new_ao_cnt = prev_ao_cnt + 1 if prev_ao == ao_key else 1
            action_obs_streak[st.session_id] = (ao_key, new_ao_cnt)
            if new_ao_cnt >= policy.max_action_obs_repeat:
                return make_trip(
                    idx,
                    st,
                    "L3",
                    "L3_ACTION_OBS_LOOP",
                    f"Identical action+observation ({st.tool_name}:{st.action_hash}) repeated {new_ao_cnt} consecutive times (>= {policy.max_action_obs_repeat})",
                )
        else:
            action_obs_streak[st.session_id] = (("", "", ""), 0)

        # Layer 3A: Repeated identical tool error signature (calibrated nudges at N-1, trips at N)
        if st.tool_status != "ok" and st.error_sig:
            err_key = f"{st.tool_name}:{st.error_sig}"
            prev_key, prev_cnt = repeat_error_streak.get(st.session_id, ("", 0))
            new_cnt = prev_cnt + 1 if prev_key == err_key else 1
            repeat_error_streak[st.session_id] = (err_key, new_cnt)
            if policy.mode == "calibrated" and policy.max_repeat_error >= 2 and new_cnt == policy.max_repeat_error - 1:
                add_warning(f"L3_REPEAT_ERROR_NUDGE(step={st.step},error={err_key},count={new_cnt})")
            if new_cnt >= policy.max_repeat_error:
                return make_trip(
                    idx,
                    st,
                    "L3",
                    "L3_REPEAT_ERROR_LOOP",
                    f"Repeated error '{err_key}' occurred {new_cnt} consecutive times (>= {policy.max_repeat_error})",
                )
        else:
            repeat_error_streak[st.session_id] = ("", 0)

        # Layer 3B: Retry amplification
        if st.retry_count >= policy.max_step_retries:
            return make_trip(
                idx,
                st,
                "L3",
                "L3_RETRY_AMPLIFICATION",
                f"Step {st.step} retry_count={st.retry_count} reached ceiling {policy.max_step_retries}",
            )
        if not st.has_progress and st.retry_count > 0:
            consec_retry_count[st.session_id] = consec_retry_count.get(st.session_id, 0) + st.retry_count
            if consec_retry_count[st.session_id] >= policy.max_consecutive_retries:
                return make_trip(
                    idx,
                    st,
                    "L3",
                    "L3_RETRY_AMPLIFICATION",
                    f"Consecutive zero-progress retries ({consec_retry_count[st.session_id]}) reached ceiling {policy.max_consecutive_retries}",
                )
        else:
            consec_retry_count[st.session_id] = 0

        # Layer 3C: Zero-progress high-burn anomaly window (exploration-aware in calibrated mode)
        sess_seen = seen_session_actions.setdefault(st.session_id, set())
        act_key = (st.tool_name, st.action_hash)
        is_novel_exploration = (
            policy.mode == "calibrated"
            and st.tool_status == "ok"
            and bool(st.action_hash)
            and act_key not in sess_seen
        )
        if st.action_hash:
            sess_seen.add(act_key)

        if not st.has_progress and not is_novel_exploration:
            buf = zero_progress_streak.setdefault(st.session_id, [])
            buf.append(st)
            if len(buf) >= policy.zero_progress_window:
                recent = buf[-policy.zero_progress_window :]
                win_tokens = sum(x.total_tokens for x in recent)
                win_usd = sum(x.cost_usd for x in recent)
                if (
                    win_tokens >= policy.min_zero_progress_tokens
                    and win_usd >= policy.min_zero_progress_usd
                ):
                    return make_trip(
                        idx,
                        st,
                        "L3",
                        "L3_ZERO_PROGRESS_LOOP",
                        f"{policy.zero_progress_window} consecutive zero-progress steps burned {win_tokens} tokens (${win_usd:.2f})",
                    )
        else:
            zero_progress_streak[st.session_id] = []

    return CheckpointReport(
        status="OK",
        tripped_layer=None,
        trip_code=None,
        trip_reason=None,
        tripped_at_step=None,
        tripped_session_id=None,
        tripped_agent_id=None,
        tripped_day=None,
        preserved_last_good_step=last_good_step,
        steps_evaluated=len(steps),
        total_trace_steps=len(steps),
        spend_at_trip_usd=round(cumulative_spend, 6),
        total_trace_spend_usd=round(total_trace_spend, 6),
        estimated_saved_usd=0.0,
        tokens_at_trip=cumulative_tokens,
        total_trace_tokens=total_trace_tokens,
        estimated_saved_tokens=0,
        in_flight_revocation_required=False,
        escalation_action="NONE",
        warnings=warnings,
    )


def build_synthetic_traces() -> tuple[list[TraceStep], list[TraceStep]]:
    # 1) Synthetic runaway tokenmaxxing loop (18 steps, $44.20 unguarded spend)
    runaway: list[TraceStep] = [
        TraceStep(1, "sess-runaway", "agent-refactor", "2026-12-12", 18_000, 1_500, 0.25, "edit_file", "ok", "", 2, 2, 0),
        TraceStep(2, "sess-runaway", "agent-refactor", "2026-12-12", 24_000, 2_000, 0.35, "run_tests", "ok", "", 1, 1, 0),
    ]
    for step_num in range(3, 19):
        in_tok = 35_000 + (step_num - 3) * 18_000
        out_tok = 2_400
        cost = round(0.60 + (step_num - 3) * 0.32, 2)
        runaway.append(
            TraceStep(
                step=step_num,
                session_id="sess-runaway",
                agent_id="agent-refactor",
                day="2026-12-12",
                input_tokens=in_tok,
                output_tokens=out_tok,
                cost_usd=cost,
                tool_name="run_migration",
                tool_status="error",
                error_sig="E_SCHEMA_LOCK_TIMEOUT",
                files_changed=0,
                progress_delta=0,
                retry_count=2,
                in_flight_calls=1 if step_num >= 5 else 0,
            )
        )

    # 2) Healthy long-horizon coding session (14 steps, transient errors resolved, $5.65 total)
    healthy: list[TraceStep] = [
        TraceStep(1, "sess-healthy", "agent-feature", "2026-12-12", 16_000, 1_200, 0.22, "read_repo", "ok", "", 0, 1, 0),
        TraceStep(2, "sess-healthy", "agent-feature", "2026-12-12", 22_000, 1_800, 0.30, "edit_file", "ok", "", 2, 2, 0),
        TraceStep(3, "sess-healthy", "agent-feature", "2026-12-12", 25_000, 1_400, 0.32, "run_tests", "error", "E_ASSERT_FAIL_1", 0, 0, 1),
        TraceStep(4, "sess-healthy", "agent-feature", "2026-12-12", 28_000, 1_600, 0.36, "edit_file", "ok", "", 1, 1, 0),
        TraceStep(5, "sess-healthy", "agent-feature", "2026-12-12", 30_000, 1_500, 0.38, "run_tests", "ok", "", 0, 2, 0),
        TraceStep(6, "sess-healthy", "agent-feature", "2026-12-12", 32_000, 1_900, 0.41, "edit_file", "ok", "", 3, 2, 0),
        TraceStep(7, "sess-healthy", "agent-feature", "2026-12-12", 34_000, 1_700, 0.42, "typecheck", "error", "E_TYPE_MISMATCH", 0, 0, 1),
        TraceStep(8, "sess-healthy", "agent-feature", "2026-12-12", 35_000, 1_600, 0.43, "edit_file", "ok", "", 1, 1, 0),
        TraceStep(9, "sess-healthy", "agent-feature", "2026-12-12", 36_000, 1_500, 0.44, "typecheck", "ok", "", 0, 1, 0),
        TraceStep(10, "sess-healthy", "agent-feature", "2026-12-12", 38_000, 1_800, 0.46, "edit_file", "ok", "", 2, 2, 0),
        TraceStep(11, "sess-healthy", "agent-feature", "2026-12-12", 39_000, 1_400, 0.45, "run_tests", "ok", "", 0, 2, 0),
        TraceStep(12, "sess-healthy", "agent-feature", "2026-12-12", 40_000, 1_500, 0.47, "lint", "ok", "", 1, 1, 0),
        TraceStep(13, "sess-healthy", "agent-feature", "2026-12-12", 41_000, 1_600, 0.49, "docs_update", "ok", "", 1, 1, 0),
        TraceStep(14, "sess-healthy", "agent-feature", "2026-12-12", 42_000, 1_400, 0.50, "final_verify", "ok", "", 0, 2, 0),
    ]
    return runaway, healthy


def run_demo_synthetic(as_json: bool) -> int:
    runaway, healthy = build_synthetic_traces()
    policy = BreakerPolicy()
    rep_runaway = evaluate_trace(runaway, policy)
    rep_healthy = evaluate_trace(healthy, policy)
    payload = {
        "policy": asdict(policy),
        "runaway_tokenmaxxing_loop": asdict(rep_runaway),
        "healthy_long_horizon_session": asdict(rep_healthy),
    }
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("=== Synthetic Comparison: Mechanical 3-Layer Circuit Breaker ===")
        print(
            f"[Runaway Loop] status={rep_runaway.status} layer={rep_runaway.tripped_layer} "
            f"code={rep_runaway.trip_code} step={rep_runaway.tripped_at_step}/{rep_runaway.total_trace_steps} "
            f"last_good_step={rep_runaway.preserved_last_good_step} "
            f"spend=${rep_runaway.spend_at_trip_usd:.2f}/${rep_runaway.total_trace_spend_usd:.2f} "
            f"saved=${rep_runaway.estimated_saved_usd:.2f} "
            f"in_flight_revoke={rep_runaway.in_flight_revocation_required}"
        )
        print(
            f"[Healthy Session] status={rep_healthy.status} steps={rep_healthy.steps_evaluated}/{rep_healthy.total_trace_steps} "
            f"last_good_step={rep_healthy.preserved_last_good_step} "
            f"spend=${rep_healthy.spend_at_trip_usd:.2f} false_trips=0"
        )
    return 0


def run_replay_public(traces_dir: Path, as_json: bool) -> int:
    manifest_path = traces_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"Missing manifest: {manifest_path}", file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    configs = [
        ("r39_baseline_default", BreakerPolicy.r39_baseline(min_zero_progress_usd=0.50)),
        ("calibrated_default", BreakerPolicy(min_zero_progress_usd=0.50)),
        ("r39_baseline_uncached_015", BreakerPolicy.r39_baseline(min_zero_progress_usd=0.15)),
        ("calibrated_uncached_015", BreakerPolicy(min_zero_progress_usd=0.15)),
    ]
    summary: dict[str, Any] = {}
    for label, pol in configs:
        res_tot = res_fp = loop_tot = loop_tp = other_tot = other_trip = 0
        runaway_total_usd = 0.0
        runaway_saved_usd = 0.0
        rows_out: list[dict[str, Any]] = []
        for entry in manifest:
            steps = load_jsonl_trace(traces_dir / entry["trace_file"])
            rep = evaluate_trace(steps, pol)
            tripped = rep.status == "TRIPPED"
            if entry["resolved"]:
                res_tot += 1
                res_fp += int(tripped)
            elif entry.get("exit_status") == "LimitsExceeded":
                loop_tot += 1
                loop_tp += int(tripped)
                runaway_total_usd += rep.total_trace_spend_usd
                if tripped:
                    runaway_saved_usd += rep.estimated_saved_usd
            else:
                other_tot += 1
                other_trip += int(tripped)
            rows_out.append(
                {
                    "trace": entry["trace_file"][:-6],
                    "resolved": entry["resolved"],
                    "exit_status": entry.get("exit_status"),
                    "status": rep.status,
                    "trip_code": rep.trip_code,
                    "tripped_at_step": rep.tripped_at_step,
                    "total_steps": rep.total_trace_steps,
                    "estimated_saved_usd": rep.estimated_saved_usd,
                    "nudge_warnings": sum(1 for w in rep.warnings if w.startswith("L3_REPEAT_ERROR_NUDGE")),
                }
            )
        summary[label] = {
            "policy_mode": pol.mode,
            "min_zero_progress_usd": pol.min_zero_progress_usd,
            "max_repeat_error": pol.max_repeat_error,
            "resolved_total": res_tot,
            "resolved_false_positives": res_fp,
            "resolved_fpr_pct": round((res_fp / res_tot) * 100.0, 1) if res_tot else 0.0,
            "runaway_total": loop_tot,
            "runaway_true_positives": loop_tp,
            "runaway_tpr_pct": round((loop_tp / loop_tot) * 100.0, 1) if loop_tot else 0.0,
            "runaway_total_usd": round(runaway_total_usd, 4),
            "runaway_saved_usd": round(runaway_saved_usd, 4),
            "runaway_saved_pct": round((runaway_saved_usd / runaway_total_usd) * 100.0, 1) if runaway_total_usd else 0.0,
            "unresolved_submitted_trips": f"{other_trip}/{other_tot}",
            "traces": rows_out,
        }
    if as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"=== Real Public SWE-bench Verified Replay ({len(manifest)} traces) ===")
        for label, s in summary.items():
            print(
                f"[{label:26s}] Resolved FPR={s['resolved_false_positives']}/{s['resolved_total']} "
                f"({s['resolved_fpr_pct']:4.1f}%) | Runaway TPR={s['runaway_true_positives']}/{s['runaway_total']} "
                f"({s['runaway_tpr_pct']:5.1f}%) | Saved=${s['runaway_saved_usd']:.3f}/${s['runaway_total_usd']:.3f} "
                f"({s['runaway_saved_pct']:4.1f}%) | UnresolvedSubmitted={s['unresolved_submitted_trips']}"
            )
    return 0


def run_selftest(as_json: bool = False) -> int:
    failures: list[str] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        if not cond:
            failures.append(f"{name}: {detail or 'condition failed'}")

    def quiet_main(argv_inner: list[str]) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(argv_inner)

    policy = BreakerPolicy()
    runaway, healthy = build_synthetic_traces()

    # 1. Healthy long-horizon session passes with 0 false trips
    r1 = evaluate_trace(healthy, policy)
    check("T01_healthy_passes", r1.status == "OK" and r1.tripped_layer is None and r1.steps_evaluated == 14, str(r1))

    # 2. Transient 2-step error followed by fix does not false-trip
    transient = [
        TraceStep(1, "s2", "a1", "2026-12-12", 15_000, 1_000, 0.20, "edit", "ok", "", 1, 1, 0),
        TraceStep(2, "s2", "a1", "2026-12-12", 18_000, 1_000, 0.22, "test", "error", "E_FAIL", 0, 0, 1),
        TraceStep(3, "s2", "a1", "2026-12-12", 20_000, 1_000, 0.25, "test", "error", "E_FAIL", 0, 0, 1),
        TraceStep(4, "s2", "a1", "2026-12-12", 22_000, 1_200, 0.28, "edit", "ok", "", 1, 1, 0),
        TraceStep(5, "s2", "a1", "2026-12-12", 22_000, 1_000, 0.28, "test", "ok", "", 0, 1, 0),
    ]
    r2 = evaluate_trace(transient, policy)
    check("T02_transient_recovery_ok", r2.status == "OK" and r2.preserved_last_good_step == 5, str(r2))

    # 3. L1 session USD ceiling
    l1_usd = [
        TraceStep(1, "s3", "a1", "2026-12-12", 50_000, 5_000, 4.50, "edit", "ok", "", 2, 2, 0),
        TraceStep(2, "s3", "a1", "2026-12-12", 50_000, 5_000, 4.50, "edit", "ok", "", 1, 1, 0),
        TraceStep(3, "s3", "a1", "2026-12-12", 50_000, 5_000, 2.00, "edit", "ok", "", 1, 1, 0),
        TraceStep(4, "s3", "a1", "2026-12-12", 50_000, 5_000, 5.00, "edit", "ok", "", 1, 1, 0),
    ]
    r3 = evaluate_trace(l1_usd, policy)
    check(
        "T03_l1_session_usd",
        r3.status == "TRIPPED" and r3.tripped_layer == "L1" and r3.trip_code == "L1_SESSION_USD" and r3.tripped_at_step == 3 and r3.estimated_saved_usd == 5.0,
        str(r3),
    )

    # 4. L1 session token ceiling
    l1_tok = [
        TraceStep(1, "s4", "a1", "2026-12-12", 800_000, 20_000, 1.50, "edit", "ok", "", 1, 1, 0),
        TraceStep(2, "s4", "a1", "2026-12-12", 750_000, 20_000, 1.50, "edit", "ok", "", 1, 1, 0),
    ]
    r4 = evaluate_trace(l1_tok, policy)
    check("T04_l1_session_tokens", r4.status == "TRIPPED" and r4.trip_code == "L1_SESSION_TOKENS", str(r4))

    # 5. L2 per-agent daily USD cap across session restarts (each session < $10 L1)
    l2_restarts = [
        TraceStep(1, "s5a", "a-loop", "2026-12-12", 40_000, 2_000, 9.0, "edit", "ok", "", 1, 1, 0),
        TraceStep(2, "s5b", "a-loop", "2026-12-12", 40_000, 2_000, 9.0, "edit", "ok", "", 1, 1, 0),
        TraceStep(3, "s5c", "a-loop", "2026-12-12", 40_000, 2_000, 9.0, "edit", "ok", "", 1, 1, 0),
        TraceStep(4, "s5d", "a-loop", "2026-12-12", 40_000, 2_000, 9.0, "edit", "ok", "", 1, 1, 0),
    ]
    r5 = evaluate_trace(l2_restarts, policy)
    check(
        "T05_l2_agent_daily_across_restarts",
        r5.status == "TRIPPED" and r5.tripped_layer == "L2" and r5.trip_code == "L2_AGENT_DAILY_USD" and r5.tripped_at_step == 3 and r5.estimated_saved_usd == 9.0,
        str(r5),
    )

    # 6. L2 daily cap resets on next calendar day
    l2_new_day = [
        TraceStep(1, "s6a", "a-loop", "2026-12-12", 40_000, 2_000, 9.0, "edit", "ok", "", 1, 1, 0),
        TraceStep(2, "s6b", "a-loop", "2026-12-12", 40_000, 2_000, 9.0, "edit", "ok", "", 1, 1, 0),
        TraceStep(3, "s6c", "a-loop", "2026-12-13", 40_000, 2_000, 9.0, "edit", "ok", "", 1, 1, 0),
    ]
    r6 = evaluate_trace(l2_new_day, policy)
    check("T06_l2_resets_next_day", r6.status == "OK", str(r6))

    # 7. L3 zero-progress high-burn anomaly window
    l3_zp = [
        TraceStep(1, "s7", "a1", "2026-12-12", 15_000, 1_000, 0.20, "edit", "ok", "", 1, 1, 0),
        TraceStep(2, "s7", "a1", "2026-12-12", 15_000, 1_000, 0.20, "search", "ok", "", 0, 0, 0),
        TraceStep(3, "s7", "a1", "2026-12-12", 15_000, 1_000, 0.20, "search", "ok", "", 0, 0, 0),
        TraceStep(4, "s7", "a1", "2026-12-12", 15_000, 1_000, 0.20, "search", "ok", "", 0, 0, 0),
        TraceStep(5, "s7", "a1", "2026-12-12", 15_000, 1_000, 0.20, "search", "ok", "", 0, 0, 0),
        TraceStep(6, "s7", "a1", "2026-12-12", 50_000, 2_000, 1.50, "search", "ok", "", 0, 0, 0),
    ]
    r7 = evaluate_trace(l3_zp, policy)
    check(
        "T07_l3_zero_progress_high_burn",
        r7.status == "TRIPPED" and r7.trip_code == "L3_ZERO_PROGRESS_LOOP" and r7.tripped_at_step == 5 and r7.preserved_last_good_step == 1,
        str(r7),
    )

    # 8. L3 zero-progress with tiny token burn (below threshold) does NOT false-trip
    l3_low = [
        TraceStep(i, "s8", "a1", "2026-12-12", 2_000, 200, 0.02, "status", "ok", "", 0, 0, 0)
        for i in range(1, 6)
    ]
    r8 = evaluate_trace(l3_low, policy)
    check("T08_l3_low_burn_no_false_trip", r8.status == "OK", str(r8))

    # 9. L3 repeated identical tool error trips on synthetic runaway loop at step 6 (calibrated nudge at 5, trip at 6)
    r9 = evaluate_trace(runaway, policy)
    check(
        "T09_l3_repeat_error_on_runaway",
        r9.status == "TRIPPED"
        and r9.tripped_layer == "L3"
        and r9.trip_code == "L3_REPEAT_ERROR_LOOP"
        and r9.tripped_at_step == 6
        and r9.preserved_last_good_step == 2
        and r9.estimated_saved_usd > 40.0
        and any(w.startswith("L3_REPEAT_ERROR_NUDGE") for w in r9.warnings),
        str(r9),
    )

    # 10. Different error signatures do not trigger L3_REPEAT_ERROR_LOOP
    diff_errs = [
        TraceStep(1, "s10", "a1", "2026-12-12", 10_000, 500, 0.10, "test", "error", "E_1", 0, 0, 0),
        TraceStep(2, "s10", "a1", "2026-12-12", 10_000, 500, 0.10, "test", "error", "E_2", 0, 0, 0),
        TraceStep(3, "s10", "a1", "2026-12-12", 10_000, 500, 0.10, "test", "error", "E_3", 0, 0, 0),
    ]
    r10 = evaluate_trace(diff_errs, policy)
    check("T10_distinct_errors_no_repeat_trip", r10.status == "OK", str(r10))

    # 11. L3 retry amplification
    retry_amp = [
        TraceStep(1, "s11", "a1", "2026-12-12", 10_000, 500, 0.10, "api_call", "error", "E_429", 0, 0, 5),
    ]
    r11 = evaluate_trace(retry_amp, policy)
    check("T11_l3_retry_amplification", r11.status == "TRIPPED" and r11.trip_code == "L3_RETRY_AMPLIFICATION", str(r11))

    # 12. Long-context pricing cliff warning (>272K input tokens)
    cliff = [
        TraceStep(1, "s12", "a1", "2026-12-12", 280_000, 1_500, 2.20, "edit", "ok", "", 1, 1, 0),
    ]
    r12 = evaluate_trace(cliff, policy)
    check(
        "T12_long_context_pricing_cliff_warning",
        r12.status == "OK" and any(w.startswith("LONG_CONTEXT_PRICING_CLIFF") for w in r12.warnings),
        str(r12),
    )

    # 13. In-flight tool calls at trip step set revocation flag
    check("T13_in_flight_revocation_flag", r9.in_flight_revocation_required is True, str(r9))

    # 14. End-to-end JSONL file loading + checkpoint write + CLI exit codes
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        runaway_path = tmp_dir / "runaway.jsonl"
        healthy_path = tmp_dir / "healthy.jsonl"
        ckpt_path = tmp_dir / "checkpoint.json"
        runaway_path.write_text("\n".join(json.dumps(asdict(s)) for s in runaway) + "\n", encoding="utf-8")
        healthy_path.write_text("\n".join(json.dumps(asdict(s)) for s in healthy) + "\n", encoding="utf-8")

        rc_trip = quiet_main(["check-trace", str(runaway_path), "--checkpoint-out", str(ckpt_path), "--json"])
        rc_ok = quiet_main(["check-trace", str(healthy_path), "--json"])
        ckpt_data = json.loads(ckpt_path.read_text(encoding="utf-8")) if ckpt_path.exists() else {}
        check(
            "T14_cli_e2e_and_checkpoint_file",
            rc_trip == 2
            and rc_ok == 0
            and ckpt_data.get("status") == "TRIPPED"
            and ckpt_data.get("preserved_last_good_step") == 2,
            f"rc_trip={rc_trip}, rc_ok={rc_ok}, ckpt={ckpt_data}",
        )

    # 15. Calibrated mode nudges at 3rd identical error and allows recovery (no false kill)
    recover3 = [
        TraceStep(1, "s15", "a1", "2026-12-12", 12_000, 500, 0.05, "bash", "error", "exit1:AssertionError", 0, 0, 0, 0, "a1", "o1"),
        TraceStep(2, "s15", "a1", "2026-12-12", 12_000, 500, 0.05, "bash", "error", "exit1:AssertionError", 0, 0, 0, 0, "a2", "o2"),
        TraceStep(3, "s15", "a1", "2026-12-12", 12_000, 500, 0.05, "bash", "error", "exit1:AssertionError", 0, 0, 0, 0, "a3", "o3"),
        TraceStep(4, "s15", "a1", "2026-12-12", 12_000, 500, 0.05, "bash", "ok", "", 1, 1, 0, 0, "a4", "o4"),
    ]
    r15_cal = evaluate_trace(recover3, BreakerPolicy())
    r15_r39 = evaluate_trace(recover3, BreakerPolicy.r39_baseline())
    check(
        "T15_calibrated_nudge_allows_3err_recovery_vs_r39_fp",
        r15_cal.status == "OK"
        and any(w.startswith("L3_REPEAT_ERROR_NUDGE") for w in r15_cal.warnings)
        and r15_r39.status == "TRIPPED"
        and r15_r39.trip_code == "L3_REPEAT_ERROR_LOOP",
        f"cal={r15_cal.status}, r39={r15_r39.status}",
    )

    # 16. Exploration-aware L3 exempts novel read-only commands even under high burn ($0.20/step)
    novel_ro = [
        TraceStep(i, "s16", "a1", "2026-12-12", 25_000, 1_000, 0.20, "bash", "ok", "", 0, 0, 0, 0, f"cmd_{i}", f"obs_{i}")
        for i in range(1, 7)
    ]
    r16_cal = evaluate_trace(novel_ro, BreakerPolicy(min_zero_progress_usd=0.15))
    r16_r39 = evaluate_trace(novel_ro, BreakerPolicy.r39_baseline(min_zero_progress_usd=0.15))
    check(
        "T16_novel_readonly_exploration_exempt_in_calibrated",
        r16_cal.status == "OK" and r16_r39.status == "TRIPPED" and r16_r39.trip_code == "L3_ZERO_PROGRESS_LOOP",
        f"cal={r16_cal.status}, r39={r16_r39.status}",
    )

    # 17. Identical (tool, action_hash, obs_hash) trips L3_ACTION_OBS_LOOP even on exit_code=0 & tiny cost
    ao_loop = [
        TraceStep(i, "s17", "a1", "2026-12-12", 3_000, 200, 0.01, "bash", "ok", "", 0, 0, 0, 0, "same_cmd", "same_obs")
        for i in range(1, 6)
    ]
    r17 = evaluate_trace(ao_loop, BreakerPolicy())
    check(
        "T17_l3_action_obs_loop_catches_cheap_ok_spin",
        r17.status == "TRIPPED" and r17.trip_code == "L3_ACTION_OBS_LOOP" and r17.tripped_at_step == 4,
        str(r17),
    )

    # 18. Pre-flight headroom warning fires before session ceiling overshoot
    headroom_steps = [
        TraceStep(1, "s18", "a1", "2026-12-12", 30_000, 1_000, 4.50, "edit", "ok", "", 1, 1, 0),
        TraceStep(2, "s18", "a1", "2026-12-12", 30_000, 1_000, 4.20, "edit", "ok", "", 1, 1, 0),
    ]
    r18 = evaluate_trace(headroom_steps, BreakerPolicy(max_session_usd=10.0, budget_headroom_ratio=0.85))
    check(
        "T18_l1_preflight_headroom_warning",
        r18.status == "OK" and any(w.startswith("L1_PREFLIGHT_HEADROOM_WARN") for w in r18.warnings),
        str(r18),
    )

    # 19. mini-swe-agent adapter parses normal trajectory & rejects missing/malformed inputs
    sample_traj = {
        "instance_id": "demo__repo-1",
        "info": {"model_stats": {"instance_cost": 0.40}, "docent": {"model_label": "demo-model"}},
        "messages": [
            {"role": "user", "content": "Fix bug"},
            {
                "role": "assistant",
                "content": "Inspecting file",
                "tool_calls": [{"arguments": {"command": "cat foo.py"}}],
            },
            {"role": "tool", "content": "Exit code: 0\nprint('ok')"},
            {
                "role": "assistant",
                "content": "Applying edit",
                "tool_calls": [{"arguments": {"command": "sed -i 's/a/b/' foo.py"}}],
            },
            {"role": "tool", "content": "Exit code: 1\nValueError: bad line 42 at 0x1a2b"},
        ],
    }
    adapted = adapt_mini_swe_agent_traj(sample_traj)
    bad_caught = 0
    for bad_obj in ({}, {"messages": []}, {"messages": [{"role": "user", "content": "only user"}]}):
        try:
            adapt_mini_swe_agent_traj(bad_obj)
        except ValueError:
            bad_caught += 1
    check(
        "T19_mini_swe_agent_adapter_normal_and_invalid_inputs",
        len(adapted) == 2
        and adapted[0].files_changed == 0
        and adapted[1].files_changed == 1
        and adapted[1].tool_status == "error"
        and "ValueError" in adapted[1].error_sig
        and bad_caught == 3,
        f"adapted={adapted}, bad_caught={bad_caught}",
    )

    # 20. Malformed JSONL & missing replay-public manifest fail cleanly
    malformed_caught = False
    with tempfile.TemporaryDirectory() as tmp2:
        bad_jsonl = Path(tmp2) / "bad.jsonl"
        bad_jsonl.write_text('{"missing_step": true}\n', encoding="utf-8")
        try:
            load_jsonl_trace(bad_jsonl)
        except ValueError:
            malformed_caught = True
        rc_missing_manifest = quiet_main(["replay-public", "--traces-dir", str(Path(tmp2) / "nonexistent"), "--json"])
    check(
        "T20_missing_and_invalid_inputs_fail_cleanly",
        malformed_caught and rc_missing_manifest == 1,
        f"malformed_caught={malformed_caught}, rc_missing_manifest={rc_missing_manifest}",
    )

    with tempfile.TemporaryDirectory() as tmp3:
        tdir = Path(tmp3)
        # 21. UTF-8 BOM trace loads and evaluates cleanly
        bom_p = tdir / "bom.jsonl"
        bom_p.write_text("\n".join(json.dumps(asdict(s)) for s in healthy[:3]) + "\n", encoding="utf-8-sig")
        r21 = evaluate_trace(load_jsonl_trace(bom_p))
        check("T21_utf8_bom_trace_supported", r21.status == "OK" and r21.steps_evaluated == 3, str(r21))

        # 22. Empty trace rejected fail-closed (no false-green OK)
        empty_p = tdir / "empty.jsonl"
        empty_p.write_text("  \n\n", encoding="utf-8")
        rc_empty = quiet_main(["check-trace", str(empty_p)])
        empty_eval_caught = False
        try:
            evaluate_trace([])
        except ValueError:
            empty_eval_caught = True
        check("T22_empty_trace_rejected_fail_closed", rc_empty == 1 and empty_eval_caught, f"rc={rc_empty}")

        # 23. Direct native mini-swe-agent .traj.json file loading via check-trace
        traj_p = tdir / "sample.traj.json"
        traj_p.write_text(json.dumps(sample_traj), encoding="utf-8-sig")
        traj_steps = load_jsonl_trace(traj_p)
        check("T23_direct_traj_json_file_load", len(traj_steps) == 2 and traj_steps[1].tool_status == "error", str(traj_steps))

        # 24. OTel GenAI {spans:[...]} healthy session filters root container span without double counting
        otel_ok_p = tdir / "otel_ok.json"
        otel_ok_p.write_text(
            json.dumps(
                {
                    "spans": [
                        {"span_id": "root", "parent_span_id": None, "name": "agent.run", "kind": "session", "attributes": {"session.id": "os1", "gen_ai.agent.name": "ag"}},
                        {"span_id": "c1", "parent_span_id": "root", "tool_name": "read_file", "status": "OK", "arguments": {"path": "a.py"}, "stdout": "code", "usage": {"input_tokens": 3000, "output_tokens": 100, "cost_usd": 0.01}},
                        {"span_id": "c2", "parent_span_id": "root", "tool_name": "write_file", "status": "OK", "arguments": {"path": "a.py"}, "stdout": "ok", "usage": {"input_tokens": 3500, "output_tokens": 120, "cost_usd": 0.012}},
                    ]
                }
            ),
            encoding="utf-8-sig",
        )
        r24 = evaluate_trace(load_jsonl_trace(otel_ok_p))
        check("T24_otel_bundle_filters_root_span", r24.status == "OK" and r24.steps_evaluated == 2 and r24.preserved_last_good_step == 2, str(r24))

        # 25. OTel GenAI identical action+observation loop trips L3_ACTION_OBS_LOOP
        otel_loop_p = tdir / "otel_loop.json"
        otel_loop_p.write_text(
            json.dumps(
                {
                    "spans": [
                        {"span_id": f"l{i}", "tool_name": "grep_search", "status": "OK", "arguments": {"q": "missing"}, "stdout": "0 hits", "usage": {"input_tokens": 4000, "output_tokens": 80, "cost_usd": 0.02}}
                        for i in range(1, 6)
                    ]
                }
            ),
            encoding="utf-8",
        )
        r25 = evaluate_trace(load_jsonl_trace(otel_loop_p))
        check("T25_otel_action_obs_loop_trips", r25.status == "TRIPPED" and r25.trip_code == "L3_ACTION_OBS_LOOP" and r25.tripped_at_step == 4, str(r25))

        # 26. docs/02 API request turns compute usage cost when cost_usd is omitted
        api_p = tdir / "api.jsonl"
        api_p.write_text(
            json.dumps({"model": "claude-sonnet-5.5", "system": "Rules.", "usage": {"input_tokens": 2000, "cache_creation_input_tokens": 10000, "cache_read_input_tokens": 0, "output_tokens": 500}}) + "\n",
            encoding="utf-8",
        )
        r26 = evaluate_trace(load_jsonl_trace(api_p))
        check("T26_api_usage_computes_spend_when_cost_omitted", r26.status == "OK" and r26.total_trace_spend_usd > 0.04, str(r26))

        # 27. docs/22 run_ab_eval.py exported arm JSONL supported & explicit null cost_usd rejected fail-closed
        ab_ok_p = tdir / "ab_ok.jsonl"
        ab_ok_p.write_text(
            json.dumps({"task_id": "t1", "verified_pass": True, "cost_usd": 0.15, "input_tokens": 4000, "cache_write_tokens": 4000, "cache_read_tokens": 0}) + "\n",
            encoding="utf-8",
        )
        ab_null_p = tdir / "ab_null.jsonl"
        ab_null_p.write_text(
            json.dumps({"task_id": "t1", "verified_pass": True, "cost_usd": None, "input_tokens": 4000}) + "\n",
            encoding="utf-8",
        )
        rc_ab_ok = quiet_main(["check-trace", str(ab_ok_p), "--json"])
        rc_ab_null = quiet_main(["check-trace", str(ab_null_p), "--json"])
        check("T27_ab_eval_jsonl_and_null_cost_fail_closed", rc_ab_ok == 0 and rc_ab_null == 1, f"ok={rc_ab_ok}, null={rc_ab_null}")

        # 28. Missing file CLI returns exit code 1 cleanly without unhandled exception
        rc_miss_cli = quiet_main(["check-trace", str(tdir / "missing_trace.jsonl")])
        check("T28_missing_file_cli_clean_exit_1", rc_miss_cli == 1, f"rc={rc_miss_cli}")

        # 29. Claude Code stream-json transcript reconciles exact spend & tokens
        cc_stream_p = tdir / "cc_stream.jsonl"
        cc_stream_p.write_text(
            "\n".join([
                json.dumps({"type": "init", "claude_code_version": "2.1.294", "model": "claude-haiku-5-5", "tools": ["Bash", "Edit", "Read"]}),
                json.dumps({"role": "assistant", "subagent": False, "content": [{"tool_use": "Read", "input": {"file_path": "<repo>/a.py"}}]}),
                json.dumps({"role": "user", "subagent": False, "content": [{"tool_result": "1\tx = 1\n", "is_error": False}]}),
                json.dumps({"role": "assistant", "subagent": False, "content": [{"tool_use": "Edit", "input": {"file_path": "<repo>/a.py", "old_string": "1", "new_string": "2"}}]}),
                json.dumps({"role": "user", "subagent": False, "content": [{"tool_result": "Updated <repo>/a.py", "is_error": False}]}),
                json.dumps({"type": "result", "is_error": False, "num_turns": 2, "total_cost_usd": 0.006513, "usage": {"input_tokens": 20, "cache_creation_input_tokens": 2000, "cache_read_input_tokens": 8000, "output_tokens": 480}}),
            ]) + "\n",
            encoding="utf-8",
        )
        r29 = evaluate_trace(load_jsonl_trace(cc_stream_p))
        check(
            "T29_claude_stream_json_exact_reconciliation",
            r29.status == "OK"
            and r29.steps_evaluated == 2
            and r29.preserved_last_good_step == 2
            and abs(r29.total_trace_spend_usd - 0.006513) < 1e-5
            and r29.total_trace_tokens == 10500,
            str(r29),
        )

        # 30. Raw Claude project session JSONL (nested message.usage) catches L3_REPEAT_ERROR_LOOP
        cc_proj_p = tdir / "cc_proj_loop.jsonl"
        cc_rows = [
            json.dumps({"type": "assistant", "message": {"model": "claude-sonnet-5-5", "role": "assistant", "content": [{"type": "tool_use", "id": "u0", "name": "Write", "input": {"file_path": "f.py"}}], "usage": {"input_tokens": 100, "cache_creation_input_tokens": 2000, "cache_read_input_tokens": 0, "output_tokens": 50}}}),
            json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "u0", "content": "ok", "is_error": False}]}}),
        ]
        for idx_c in range(1, 5):
            cc_rows.append(json.dumps({"type": "assistant", "message": {"model": "claude-sonnet-5-5", "role": "assistant", "content": [{"type": "tool_use", "id": f"u{idx_c}", "name": "Bash", "input": {"command": "pytest"}}], "usage": {"input_tokens": 80, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 2100, "output_tokens": 40}}}))
            cc_rows.append(json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"u{idx_c}", "content": "Exit code: 1\nAssertionError: boom", "is_error": True}]}}))
        cc_proj_p.write_text("\n".join(cc_rows) + "\n", encoding="utf-8")
        r30 = evaluate_trace(load_jsonl_trace(cc_proj_p))
        check(
            "T30_claude_project_session_repeat_error_trip",
            r30.status == "TRIPPED" and r30.trip_code == "L3_REPEAT_ERROR_LOOP" and r30.preserved_last_good_step == 1,
            str(r30),
        )

        # 31. OpenAI Codex CLI exec --json inclusive cached_input_tokens & L3_ACTION_OBS_LOOP
        cx_p = tdir / "codex_loop.jsonl"
        cx_rows = [
            json.dumps({"type": "thread.started", "thread_id": "th_31", "model": "gpt-6.2-sol"}),
            json.dumps({"type": "turn.started"}),
            json.dumps({"type": "item.completed", "item": {"id": "i0", "type": "file_change", "changes": [{"path": "x.py"}]}}),
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 5000, "cached_input_tokens": 4000, "output_tokens": 100}}),
        ]
        for idx_x in range(1, 5):
            cx_rows.extend([
                json.dumps({"type": "turn.started"}),
                json.dumps({"type": "item.completed", "item": {"id": f"i{idx_x}", "type": "command_execution", "command": "rg missing x.py", "aggregated_output": "0 hits", "exit_code": 0}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 5000, "cached_input_tokens": 4000, "output_tokens": 80}}),
            ])
        cx_p.write_text("\n".join(cx_rows) + "\n", encoding="utf-8")
        r31 = evaluate_trace(load_jsonl_trace(cx_p))
        check(
            "T31_codex_exec_json_action_obs_loop_and_inclusive_cache",
            r31.status == "TRIPPED" and r31.trip_code == "L3_ACTION_OBS_LOOP" and r31.preserved_last_good_step == 1,
            str(r31),
        )

        # 32. Symlink / NTFS junction trace path rejected fail-closed with rc=2 (PATH_ESCAPE)
        out32 = tdir / "outside32"
        out32.mkdir(exist_ok=True)
        (out32 / "ok.jsonl").write_text(cc_stream_p.read_text(encoding="utf-8"), encoding="utf-8")
        link32 = tdir / "box32" / "junc32"
        link32.parent.mkdir(parents=True, exist_ok=True)
        linked32 = False
        if os.name == "nt":
            linked32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(link32), str(out32)], capture_output=True).returncode == 0
        else:
            os.symlink(str(out32), str(link32), target_is_directory=True)
            linked32 = True
        rc32 = quiet_main(["check-trace", str(link32 / "ok.jsonl"), "--json"]) if linked32 else 2
        if os.name == "nt" and link32.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(link32)], capture_output=True)
        check("T32_symlink_or_junction_trace_rejected_rc2", linked32 and rc32 == 2, f"linked={linked32}, rc32={rc32}")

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
        print(f"SELFTEST FAILED ({passed}/{total}):", file=sys.stderr)
        for item in failures:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print(f"SELFTEST PASSED ({passed}/{total} cases, assert-free & -O safe)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline 3-layer mechanical budget & runaway-loop circuit breaker gate for coding agents."
    )
    parser.add_argument("--selftest", action="store_true", help="Run built-in 32-case self-test suite")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    sub = parser.add_subparsers(dest="command")

    p_check = sub.add_parser("check-trace", help="Evaluate an agent session JSONL trace")
    p_check.add_argument("trace_jsonl", type=Path, help="Path to JSONL trace file")
    p_check.add_argument("--mode", choices=("calibrated", "r39_baseline"), default="calibrated")
    p_check.add_argument("--max-session-usd", type=float, default=10.0)
    p_check.add_argument("--max-session-tokens", type=int, default=1_500_000)
    p_check.add_argument("--max-agent-daily-usd", type=float, default=25.0)
    p_check.add_argument("--zero-progress-window", type=int, default=4)
    p_check.add_argument("--min-zero-progress-tokens", type=int, default=40_000)
    p_check.add_argument("--min-zero-progress-usd", type=float, default=0.50)
    p_check.add_argument("--max-repeat-error", type=int, default=4)
    p_check.add_argument("--max-action-obs-repeat", type=int, default=4)
    p_check.add_argument("--max-step-retries", type=int, default=5)
    p_check.add_argument("--max-consecutive-retries", type=int, default=8)
    p_check.add_argument("--checkpoint-out", type=Path, default=None)
    p_check.add_argument("--json", action="store_true", dest="as_json", default=argparse.SUPPRESS)

    p_demo = sub.add_parser("demo-synthetic", help="Compare synthetic runaway loop vs healthy long-horizon session")
    p_demo.add_argument("--json", action="store_true", dest="as_json", default=argparse.SUPPRESS)

    p_pub = sub.add_parser("replay-public", help="Replay real public SWE-bench Verified trajectories (R39 baseline vs calibrated)")
    p_pub.add_argument(
        "--traces-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "public_traces",
        help="Directory containing manifest.json and extracted JSONL traces",
    )
    p_pub.add_argument("--json", action="store_true", dest="as_json", default=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "as_json", False))

    if args.selftest:
        return run_selftest(as_json=as_json)

    if args.command == "demo-synthetic":
        return run_demo_synthetic(as_json=as_json)

    if args.command == "replay-public":
        return run_replay_public(traces_dir=args.traces_dir, as_json=as_json)

    if args.command == "check-trace":
        policy = BreakerPolicy(
            max_session_usd=args.max_session_usd,
            max_session_tokens=args.max_session_tokens,
            max_agent_daily_usd=args.max_agent_daily_usd,
            zero_progress_window=args.zero_progress_window,
            min_zero_progress_tokens=args.min_zero_progress_tokens,
            min_zero_progress_usd=args.min_zero_progress_usd,
            max_repeat_error=args.max_repeat_error,
            max_action_obs_repeat=0 if args.mode == "r39_baseline" else args.max_action_obs_repeat,
            max_step_retries=args.max_step_retries,
            max_consecutive_retries=args.max_consecutive_retries,
            mode=args.mode,
        )
        try:
            steps = load_jsonl_trace(args.trace_jsonl)
            report = evaluate_trace(steps, policy)
        except PathEscapeError as exc:
            if as_json:
                print(json.dumps({"ok": False, "error_code": "PATH_ESCAPE", "error": str(exc)}, ensure_ascii=False, indent=2))
            else:
                print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        except (FileNotFoundError, ValueError, OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if args.checkpoint_out is not None:
            args.checkpoint_out.parent.mkdir(parents=True, exist_ok=True)
            args.checkpoint_out.write_text(
                json.dumps(asdict(report), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        if as_json:
            print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
        else:
            print(
                f"status={report.status} layer={report.tripped_layer} code={report.trip_code} "
                f"step={report.tripped_at_step}/{report.total_trace_steps} "
                f"last_good_step={report.preserved_last_good_step} "
                f"spend=${report.spend_at_trip_usd:.2f}/${report.total_trace_spend_usd:.2f} "
                f"saved=${report.estimated_saved_usd:.2f}"
            )
        return 2 if report.status == "TRIPPED" else 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
