#!/usr/bin/env python3
"""Offline OpenTelemetry GenAI / JSONL trace debugger & minimal regression fixture exporter.

Zero third-party dependencies (Python 3 stdlib only).
Detects 4 MAST/TRAIL-aligned silent-failure classes even when the root span reports HTTP 200 / OK:
  1. TOOL_LOOP                  - Repeated identical tool calls (>=threshold) or A-B-A-B oscillation.
  2. STALE_CONTEXT_OVERWRITE    - Write/edit uses a stale base_hash/version invalidated by newer state.
  3. PARAMETER_HALLUCINATION    - Schema mismatch, placeholder args, or unknown file path vs manifest.
  4. SWALLOWED_ERROR_FAKE_GREEN - Root reports OK/PASS despite unrecovered child error, length
                                  truncation, or zero-executed/skipped test suite.

Exports a minimal causal slice as a deterministic JSON regression fixture that reproduces the
exact findings when fed back into this analyzer.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

PLACEHOLDER_PATTERNS = [
    re.compile(r"<insert_[^>]+>", re.IGNORECASE),
    re.compile(r"\bTODO_[A-Z0-9_]+\b"),
    re.compile(r"/path/to/", re.IGNORECASE),
    re.compile(r"\bplaceholder_[a-z0-9_]+\b", re.IGNORECASE),
]

READ_TOOL_HINTS = {"read_file", "view_file", "get_file", "cat", "batch_read"}
READ_EXACT_NAMES = {"read"}
WRITE_TOOL_HINTS = {"write_file", "edit_file", "patch_file", "apply_patch", "replace_file", "batch_edit"}
WRITE_EXACT_NAMES = {"write", "edit", "multiedit", "notebookedit"}
EDIT_EXISTING_TOOL_HINTS = {"edit_file", "patch_file", "apply_patch", "replace_file", "batch_edit"}
EDIT_EXISTING_EXACT_NAMES = {"edit", "multiedit"}
TEST_TOOL_HINTS = {"run_tests", "pytest", "npm_test", "run_shell", "execute_bash", "run_checks"}
TEST_EXACT_NAMES = {"bash", "shell", "command_execution"}

WORKSPACE_SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".turbo",
    ".cache",
    ".next",
    ".svelte-kit",
    "dist",
    "build",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
}

TEST_CMD_RE = re.compile(
    r"(?:^|[;&|\s])(?:pytest|python3?\s+-m\s+(?:pytest|unittest)|npx\s+vitest|vitest\s+run|jest\b|npm\s+test|pnpm\s+(?:run\s+)?test|yarn\s+test|node\s+--test|cargo\s+test|go\s+test)\b",
    re.IGNORECASE,
)


def _is_link_or_junction(p: Path) -> bool:
    try:
        is_junc = getattr(os.path, "isjunction", None)
        return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)()) or bool(is_junc and is_junc(p))
    except OSError:
        return False


def collect_workspace_known_paths(workspace_root: Path) -> Set[str]:
    root_res = workspace_root.resolve()
    paths: Set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root_res, followlinks=False):
        cur = Path(dirpath)
        dirnames[:] = [
            d for d in dirnames
            if d not in WORKSPACE_SKIP_DIRS and not _is_link_or_junction(cur / d)
        ]
        for fn in filenames:
            fp = cur / fn
            if _is_link_or_junction(fp):
                continue
            paths.add(fp.relative_to(root_res).as_posix())
    return paths


@dataclass
class TraceFinding:
    failure_class: str  # TOOL_LOOP | STALE_CONTEXT_OVERWRITE | PARAMETER_HALLUCINATION | SWALLOWED_ERROR_FAKE_GREEN
    mast_category: str
    severity: str       # BLOCK | WARN
    root_cause_span_id: str
    message: str
    causal_span_ids: List[str]


def _get_attr(span: Dict[str, Any], key: str, default: Any = None) -> Any:
    attrs = span.get("attributes")
    if isinstance(attrs, dict) and key in attrs:
        return attrs[key]
    return span.get(key, default)


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _parse_args(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {"_raw": raw}
    return {}


def _strip_repo_placeholder(raw: str) -> Tuple[str, bool]:
    cleaned = raw.strip().replace("\\", "/")
    if cleaned == "<repo>":
        return "", True
    if cleaned.startswith("<repo>/"):
        return cleaned[len("<repo>/") :], True
    return cleaned, False


def _is_scratch_tmp_path(raw: str) -> bool:
    s = raw.strip().replace("\\", "/")
    return s in ("<tmp>", "/tmp") or s.startswith(("<tmp>/", "/tmp/"))


def _norm_workspace_path(raw: str) -> str:
    cleaned, _ = _strip_repo_placeholder(raw)
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    if not cleaned:
        return ""
    norm = posixpath.normpath(cleaned)
    return "" if norm == "." else norm


def _is_escaping_rel_path(norm_p: str) -> bool:
    return norm_p == ".." or norm_p.startswith("../")


def _extract_tool_paths(args: Dict[str, Any], sp: Dict[str, Any]) -> List[str]:
    found: List[str] = []
    for k in ("path", "file_path", "filePath", "TargetFile", "AbsolutePath"):
        val = args.get(k)
        if isinstance(val, str) and val.strip():
            found.append(val.strip())
    attr_p = _get_attr(sp, "file.path")
    if isinstance(attr_p, str) and attr_p.strip():
        found.append(attr_p.strip())
    for list_key in ("items", "edits"):
        arr = args.get(list_key)
        if isinstance(arr, list):
            for entry in arr:
                if isinstance(entry, dict):
                    for k in ("filePath", "path", "file_path"):
                        val = entry.get(k)
                        if isinstance(val, str) and val.strip():
                            found.append(val.strip())
    return found


def _parse_stdout_test_counts(text: str) -> Tuple[Optional[int], int]:
    if not text.strip():
        return None, 0
    clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
    # Strip Vitest/Jest file-level summary line ("Test Files 1 passed (1)") so file counts never inflate or mask 0-test runs
    clean_no_suite_hdr = re.sub(r"(?im)^\s*Test\s+Files\b.*$", "", clean)
    ran_matches: List[int] = []
    for pat in (
        r"\bRan\s+(\d+)\s+tests?\b",
        r"(?m)^[#ℹ]\s*pass\s+(\d+)\b",
        r"\b(\d+)\s+passed\b",
    ):
        for m in re.findall(pat, clean_no_suite_hdr):
            ran_matches.append(int(m))
    skipped = (
        sum(int(m) for m in re.findall(r"\bskipped=(\d+)\b", clean_no_suite_hdr))
        + sum(int(m) for m in re.findall(r"(?m)^[#ℹ]\s*(?:skipped|todo|cancelled)\s+(\d+)\b", clean_no_suite_hdr))
        + sum(int(m) for m in re.findall(r"\b(\d+)\s+(?:skipped|todo|cancelled)\b", clean_no_suite_hdr))
    )
    if not ran_matches:
        if re.search(r"\bno tests ran\b", clean_no_suite_hdr, re.I):
            return 0, skipped
        if re.search(r"(?im)^\s*Tests\s+\d+\s+(?:skipped|todo)\b", clean_no_suite_hdr):
            return 0, skipped
        return None, skipped
    return sum(ran_matches), skipped


def load_trace_bundle(
    text: str,
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Dict[str, Any]]], Optional[Set[str]], bool]:
    """Load spans plus any embedded regression-fixture metadata (tool_schemas, known_paths, forbid_skipped)."""
    stripped = text.lstrip("\ufeff").strip()
    embedded_schemas: Optional[Dict[str, Dict[str, Any]]] = None
    embedded_paths: Optional[Set[str]] = None
    embedded_forbid_skipped = False
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            if isinstance(data, dict) and (isinstance(data.get("minimal_spans"), list) or isinstance(data.get("spans"), list)):
                if isinstance(data.get("tool_schemas"), dict):
                    embedded_schemas = data["tool_schemas"]
                if isinstance(data.get("known_paths"), list):
                    embedded_paths = {str(p) for p in data["known_paths"] if str(p).strip()}
                if data.get("forbid_skipped") is True:
                    embedded_forbid_skipped = True
        except json.JSONDecodeError:
            pass
    return load_spans_from_text(stripped), embedded_schemas, embedded_paths, embedded_forbid_skipped


def _convert_cli_transcript_to_spans(objs: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
    """Convert Claude Code stream-json / project session JSONL or Codex exec --json into canonical spans."""
    if not objs:
        return None

    # 1. Codex CLI `exec --json` event stream
    if any(r.get("type") in ("thread.started", "item.completed", "turn.completed") for r in objs):
        root_err = any(r.get("type") in ("turn.failed", "error") for r in objs)
        out_codex: List[Dict[str, Any]] = [{
            "span_id": "codex_root",
            "name": "invoke_agent codex",
            "status": "ERROR" if root_err else "OK",
            "attributes": {
                "gen_ai.operation.name": "invoke_agent",
                "agent.final_verdict": "FAIL" if root_err else "PASS",
            },
        }]
        idx_c = 0
        for r in objs:
            if r.get("type") != "item.completed" or not isinstance(r.get("item"), dict):
                continue
            item = r["item"]
            itype = str(item.get("type", ""))
            if itype == "command_execution":
                idx_c += 1
                ec = _safe_int(item.get("exit_code"))
                is_err = (ec is not None and ec != 0) or str(item.get("status", "")).lower() == "failed"
                out_codex.append({
                    "span_id": str(item.get("id") or f"cmd_{idx_c}"),
                    "parent_span_id": "codex_root",
                    "name": "execute_tool command_execution",
                    "status": "ERROR" if is_err else "OK",
                    "attributes": {
                        "gen_ai.operation.name": "execute_tool",
                        "gen_ai.tool.name": "command_execution",
                        "gen_ai.tool.call.arguments": {"command": str(item.get("command", ""))},
                        "tool.stdout": str(item.get("aggregated_output", "")),
                        **({"process.exit_code": ec} if ec is not None else {}),
                    },
                })
            elif itype == "mcp_tool_call":
                idx_c += 1
                t_name = str(item.get("tool") or item.get("name") or "mcp_tool")
                is_err = str(item.get("status", "")).lower() in ("failed", "error") or bool(item.get("error"))
                out_codex.append({
                    "span_id": str(item.get("id") or f"mcp_{idx_c}"),
                    "parent_span_id": "codex_root",
                    "name": f"execute_tool {t_name}",
                    "status": "ERROR" if is_err else "OK",
                    "attributes": {
                        "gen_ai.operation.name": "execute_tool",
                        "gen_ai.tool.name": t_name,
                        "gen_ai.tool.call.arguments": item.get("arguments") if isinstance(item.get("arguments"), dict) else {},
                        "tool.stdout": str(item.get("result", "")),
                    },
                })
        return out_codex

    # 2. Claude Code `stream-json` or modern project session JSONL
    is_claude_stream = any(
        (r.get("type") == "init" and ("claude_code_version" in r or isinstance(r.get("tools"), list)))
        or (r.get("type") == "result" and ("num_turns" in r or "is_error" in r))
        or (r.get("role") in ("assistant", "user") and isinstance(r.get("content"), list))
        or (r.get("type") in ("assistant", "user") and isinstance(r.get("message"), dict))
        for r in objs
    )
    if not is_claude_stream:
        return None

    res_objs = [r for r in objs if r.get("type") == "result"]
    root_is_err = bool(res_objs and (res_objs[-1].get("is_error") is True or str(res_objs[-1].get("subtype", "")).startswith("error")))
    spans_out: List[Dict[str, Any]] = [{
        "span_id": "claude_session_root",
        "name": "invoke_agent claude_code",
        "status": "ERROR" if root_is_err else "OK",
        "attributes": {
            "gen_ai.operation.name": "invoke_agent",
            "agent.final_verdict": "FAIL" if root_is_err else "PASS",
        },
    }]

    pending_by_id: Dict[str, Dict[str, Any]] = {}
    pending_fifo_main: List[Dict[str, Any]] = []
    pending_fifo_sub: List[Dict[str, Any]] = []
    call_seq = 0

    for r in objs:
        msg = r.get("message") if isinstance(r.get("message"), dict) else r
        role = str(msg.get("role") or r.get("type") or "").lower()
        is_sub = bool(r.get("subagent", False))
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        lane_fifo = pending_fifo_sub if is_sub else pending_fifo_main

        if role == "assistant":
            for blk in content:
                if not isinstance(blk, dict):
                    continue
                t_name = None
                t_input: Dict[str, Any] = {}
                t_id: Optional[str] = None
                if "tool_use" in blk and isinstance(blk.get("tool_use"), str):
                    t_name = blk["tool_use"]
                    t_input = blk.get("input") if isinstance(blk.get("input"), dict) else {}
                    t_id = str(blk["id"]) if blk.get("id") else None
                elif blk.get("type") == "tool_use" and blk.get("name"):
                    t_name = str(blk["name"])
                    t_input = blk.get("input") if isinstance(blk.get("input"), dict) else {}
                    t_id = str(blk["id"]) if blk.get("id") else None
                if t_name:
                    call_seq += 1
                    sp_obj: Dict[str, Any] = {
                        "span_id": t_id or f"call_{call_seq}",
                        "parent_span_id": "claude_session_root",
                        "name": f"execute_tool {t_name}",
                        "status": "OK",
                        "attributes": {
                            "gen_ai.operation.name": "execute_tool",
                            "gen_ai.tool.name": t_name,
                            "gen_ai.tool.call.arguments": t_input,
                            "claude.subagent": is_sub,
                        },
                    }
                    spans_out.append(sp_obj)
                    if t_id:
                        pending_by_id[t_id] = sp_obj
                    lane_fifo.append(sp_obj)
        elif role == "user":
            for blk in content:
                if not isinstance(blk, dict):
                    continue
                is_res_blk = "tool_result" in blk or blk.get("type") == "tool_result"
                if not is_res_blk:
                    continue
                raw_res = blk.get("tool_result") if "tool_result" in blk else blk.get("content", "")
                res_text = raw_res if isinstance(raw_res, str) else json.dumps(raw_res, ensure_ascii=False)
                is_err = blk.get("is_error") is True
                tu_id = str(blk["tool_use_id"]) if blk.get("tool_use_id") else None
                matched_sp: Optional[Dict[str, Any]] = None
                if tu_id and tu_id in pending_by_id:
                    matched_sp = pending_by_id.pop(tu_id)
                    if matched_sp in lane_fifo:
                        lane_fifo.remove(matched_sp)
                elif lane_fifo:
                    matched_sp = lane_fifo.pop(0)
                if matched_sp is not None:
                    attrs = matched_sp["attributes"]
                    attrs["tool.stdout"] = res_text
                    if is_err:
                        matched_sp["status"] = "ERROR"
                        attrs["error.type"] = "ToolResultError"
                        m_ec = re.search(r"\bExit code\s+(\d+)\b", res_text)
                        attrs["process.exit_code"] = int(m_ec.group(1)) if m_ec and int(m_ec.group(1)) != 0 else 1
                    else:
                        attrs["process.exit_code"] = 0
    return spans_out


def load_spans_from_text(text: str) -> List[Dict[str, Any]]:
    """Load spans from OTel JSON (list, {spans:[...]}, {minimal_spans:[...]}, or OTLP resourceSpans) or JSONL."""
    stripped = text.lstrip("\ufeff").strip()
    if not stripped:
        return []

    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = json.loads(stripped)
            if isinstance(data, list):
                raw_list = [s for s in data if isinstance(s, dict)]
                conv = _convert_cli_transcript_to_spans(raw_list)
                return conv if conv is not None else raw_list
            if isinstance(data, dict):
                if isinstance(data.get("spans"), list):
                    return [s for s in data["spans"] if isinstance(s, dict)]
                if isinstance(data.get("minimal_spans"), list):
                    return [s for s in data["minimal_spans"] if isinstance(s, dict)]
                # Support simplified OTLP resourceSpans structure
                if isinstance(data.get("resourceSpans"), list):
                    flat: List[Dict[str, Any]] = []
                    for rs in data["resourceSpans"]:
                        for ss in rs.get("scopeSpans", []):
                            for sp in ss.get("spans", []):
                                if isinstance(sp, dict):
                                    flat.append(sp)
                    return flat
                # Single span object
                if "span_id" in data or "spanId" in data or "name" in data:
                    return [data]
        except json.JSONDecodeError:
            pass

    # Fallback: JSONL (one JSON span or CLI event per line)
    spans: List[Dict[str, Any]] = []
    for idx, line in enumerate(stripped.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at line {idx}: {exc}") from exc
        if isinstance(obj, dict):
            spans.append(obj)
    converted = _convert_cli_transcript_to_spans(spans)
    return converted if converted is not None else spans


def _span_id(span: Dict[str, Any], fallback_idx: int) -> str:
    sid = span.get("span_id") or span.get("spanId")
    if sid:
        return str(sid)
    if "step" in span and not isinstance(span.get("step"), bool):
        return f"step_{span['step']}"
    return f"span_{fallback_idx}"


def _parent_id(span: Dict[str, Any]) -> Optional[str]:
    pid = span.get("parent_span_id") or span.get("parentSpanId")
    return str(pid) if pid else None


def _is_flat_step_trace(spans: List[Dict[str, Any]]) -> bool:
    if not spans:
        return False
    has_otel = any(
        isinstance(sp.get("attributes"), dict)
        or _parent_id(sp) is not None
        or "gen_ai.operation.name" in sp
        for sp in spans
    )
    if has_otel:
        return False
    return any("tool_name" in sp or "action_hash" in sp or "step" in sp for sp in spans)


def _safe_int(val: Any) -> Optional[int]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _is_ok_status(span: Dict[str, Any]) -> bool:
    status = span.get("status", "OK")
    if isinstance(status, dict):
        code = str(status.get("code", "OK")).upper()
    else:
        code = str(status).upper()
    http_code = _safe_int(_get_attr(span, "http.response.status_code"))
    if http_code is not None and http_code >= 400:
        return False
    tool_status = str(span.get("tool_status", "")).strip().lower()
    if tool_status in {"error", "fail", "failed"}:
        return False
    exit_code = _safe_int(_get_attr(span, "process.exit_code", _get_attr(span, "exit_code")))
    if exit_code is not None and exit_code != 0:
        return False
    return code in {"OK", "UNSET", "STATUS_CODE_OK", "0", "200", "PASS"}


def _is_error_span(span: Dict[str, Any]) -> bool:
    if not _is_ok_status(span):
        return True
    if _get_attr(span, "error.type"):
        return True
    exit_code = _safe_int(_get_attr(span, "process.exit_code", _get_attr(span, "exit_code")))
    if exit_code is not None and exit_code != 0:
        return True
    return False


def _is_eval_arm_jsonl(spans: List[Dict[str, Any]]) -> bool:
    return bool(spans) and all("verified_pass" in sp for sp in spans)


def _is_read_tool_name(tname_l: str) -> bool:
    return tname_l in READ_EXACT_NAMES or any(h in tname_l for h in READ_TOOL_HINTS)


def _is_write_tool_name(tname_l: str) -> bool:
    return tname_l in WRITE_EXACT_NAMES or any(h in tname_l for h in WRITE_TOOL_HINTS)


def _is_edit_existing_tool_name(tname_l: str) -> bool:
    return tname_l in EDIT_EXISTING_EXACT_NAMES or any(h in tname_l for h in EDIT_EXISTING_TOOL_HINTS)


def _is_test_tool_name(tname_l: str) -> bool:
    return tname_l in TEST_EXACT_NAMES or any(h in tname_l for h in TEST_TOOL_HINTS)


def _is_test_invocation(tname_l: str, args: Dict[str, Any], sp: Dict[str, Any]) -> bool:
    if sp.get("is_test") is True:
        return True
    if tname_l in {"pytest", "run_tests", "npm_test", "run_checks"}:
        return True
    cmd = str(args.get("command") or args.get("cmd") or "")
    if cmd and "pkill" not in cmd.lower() and TEST_CMD_RE.search(cmd):
        return True
    return False


def analyze_trace(
    spans: List[Dict[str, Any]],
    tool_schemas: Optional[Dict[str, Dict[str, Any]]] = None,
    known_paths: Optional[Set[str]] = None,
    loop_threshold: int = 3,
    forbid_skipped: bool = False,
    workspace_cwd_rel: str = "",
) -> Dict[str, Any]:
    """Analyze OTel GenAI spans, Claude/Codex transcripts, or docs/22 evaluation JSONL for silent failures."""
    findings: List[TraceFinding] = []
    tool_schemas = tool_schemas or {}
    norm_cwd = _norm_workspace_path(workspace_cwd_rel)
    norm_known: Optional[Set[str]] = (
        {_norm_workspace_path(p) for p in known_paths if _norm_workspace_path(p)}
        if known_paths is not None
        else None
    )
    created_in_trace: Set[str] = set()

    if isinstance(loop_threshold, bool) or not isinstance(loop_threshold, int) or loop_threshold < 2:
        return {
            "verdict": "INVALID_TRACE",
            "span_count": len(spans),
            "findings": [],
            "root_span_id": None,
            "error": "loop_threshold must be an integer >= 2",
        }

    if not spans:
        return {
            "verdict": "INVALID_TRACE",
            "span_count": 0,
            "findings": [],
            "root_span_id": None,
        }

    # Support docs/22 `run_ab_eval.py --export-jsonl-dir` arm JSONL records
    if _is_eval_arm_jsonl(spans):
        for idx, row in enumerate(spans):
            tid = str(row.get("task_id") or row.get("base_task_id") or f"trial_{idx}")
            if row.get("known_bad_rejected") is False:
                findings.append(
                    TraceFinding(
                        failure_class="SWALLOWED_ERROR_FAKE_GREEN",
                        mast_category="Task Verification / Uncalibrated Verifier",
                        severity="BLOCK",
                        root_cause_span_id=tid,
                        message=f"Evaluation trial '{tid}' failed Known-Bad Mutation rejection (known_bad_rejected=false).",
                        causal_span_ids=[tid],
                    )
                )
            if row.get("verified_pass") is not True:
                findings.append(
                    TraceFinding(
                        failure_class="SWALLOWED_ERROR_FAKE_GREEN",
                        mast_category="Task Verification / Failed Evaluation Trial",
                        severity="BLOCK",
                        root_cause_span_id=tid,
                        message=f"Evaluation trial '{tid}' reported verified_pass={row.get('verified_pass')!r}.",
                        causal_span_ids=[tid],
                    )
                )
        verdict = "PASS" if not findings else "FAIL_DETECTED"
        return {
            "verdict": verdict,
            "span_count": len(spans),
            "tool_event_count": len(spans),
            "root_span_id": str(spans[0].get("task_id") or "trial_0"),
            "finding_count": len(findings),
            "failure_classes": sorted({f.failure_class for f in findings}),
            "findings": [asdict(f) for f in findings],
        }

    is_flat_step = _is_flat_step_trace(spans)
    id_to_span: Dict[str, Dict[str, Any]] = {}
    ordered_ids: List[str] = []
    for i, sp in enumerate(spans):
        sid = _span_id(sp, i)
        if sid in id_to_span:
            sid = f"{sid}_{i}"
        id_to_span[sid] = sp
        ordered_ids.append(sid)

    # Identify root invoke_agent span (or first span with no parent; last step for flat step-stream JSONL)
    if is_flat_step:
        root_sid = ordered_ids[-1]
    else:
        root_sid = ordered_ids[0]
        found_parentless = False
        for sid in ordered_ids:
            sp = id_to_span[sid]
            op = str(_get_attr(sp, "gen_ai.operation.name", "")).lower()
            if op == "invoke_agent":
                root_sid = sid
                break
            if _parent_id(sp) is None and not found_parentless:
                root_sid = sid
                found_parentless = True
    root_span = id_to_span[root_sid]
    root_claims_ok = _is_ok_status(root_span) and str(
        _get_attr(root_span, "agent.final_verdict", "PASS")
    ).upper() in {"PASS", "OK", "SUCCESS", "DONE"}

    # Collect tool spans in order
    tool_events: List[Tuple[str, str, Dict[str, Any], Dict[str, Any]]] = []
    for sid in ordered_ids:
        sp = id_to_span[sid]
        op = str(_get_attr(sp, "gen_ai.operation.name", "")).lower()
        tname = _get_attr(sp, "gen_ai.tool.name") or sp.get("tool_name")
        if op == "execute_tool" or tname:
            tname_s = str(tname or sp.get("name", "unknown_tool"))
            args = _parse_args(_get_attr(sp, "gen_ai.tool.call.arguments", _get_attr(sp, "arguments")))
            if not args and "action_hash" in sp:
                args = {"action_hash": sp["action_hash"]}
            tool_events.append((sid, tname_s, args, sp))

    # --- Detector 1: TOOL_LOOP (identical repetition or A-B-A-B oscillation) ---
    sig_history: List[Tuple[str, str]] = []
    for sid, tname, args, _ in tool_events:
        sig = f"{tname}:{_canonical_json(args)}"
        sig_history.append((sid, sig))

    # Consecutive identical calls >= loop_threshold
    run_sids: List[str] = []
    prev_sig: Optional[str] = None
    reported_loop_sids: Set[str] = set()
    for sid, sig in sig_history:
        if sig == prev_sig:
            run_sids.append(sid)
        else:
            if len(run_sids) >= loop_threshold:
                findings.append(
                    TraceFinding(
                        failure_class="TOOL_LOOP",
                        mast_category="Task Verification / Execution Loop",
                        severity="BLOCK",
                        root_cause_span_id=run_sids[0],
                        message=f"Identical tool call repeated {len(run_sids)}x consecutively ({prev_sig[:90]}).",
                        causal_span_ids=list(run_sids),
                    )
                )
                reported_loop_sids.update(run_sids)
            prev_sig = sig
            run_sids = [sid]
    if len(run_sids) >= loop_threshold and prev_sig is not None:
        findings.append(
            TraceFinding(
                failure_class="TOOL_LOOP",
                mast_category="Task Verification / Execution Loop",
                severity="BLOCK",
                root_cause_span_id=run_sids[0],
                message=f"Identical tool call repeated {len(run_sids)}x consecutively ({prev_sig[:90]}).",
                causal_span_ids=list(run_sids),
            )
        )
        reported_loop_sids.update(run_sids)

    # A -> B -> A -> B oscillation
    if len(sig_history) >= 4:
        for i in range(len(sig_history) - 3):
            s0, sig0 = sig_history[i]
            s1, sig1 = sig_history[i + 1]
            s2, sig2 = sig_history[i + 2]
            s3, sig3 = sig_history[i + 3]
            if sig0 != sig1 and sig0 == sig2 and sig1 == sig3 and s0 not in reported_loop_sids:
                findings.append(
                    TraceFinding(
                        failure_class="TOOL_LOOP",
                        mast_category="Task Verification / Execution Loop",
                        severity="BLOCK",
                        root_cause_span_id=s0,
                        message="Oscillating 2-step tool loop (A -> B -> A -> B) without state progress.",
                        causal_span_ids=[s0, s1, s2, s3],
                    )
                )
                reported_loop_sids.update({s0, s1, s2, s3})
                break

    # --- Detector 2: STALE_CONTEXT_OVERWRITE ---
    # Track latest known version/hash per file path across read/write/external-mutation spans
    latest_file_state: Dict[str, Tuple[str, str]] = {}  # path -> (version_hash, span_id)
    for sid in ordered_ids:
        sp = id_to_span[sid]
        op = str(_get_attr(sp, "gen_ai.operation.name", "")).lower()
        tname = str(_get_attr(sp, "gen_ai.tool.name") or sp.get("name", "")).lower()
        args = _parse_args(_get_attr(sp, "gen_ai.tool.call.arguments", _get_attr(sp, "arguments")))
        raw_paths = _extract_tool_paths(args, sp)
        if not raw_paths:
            continue
        path = _norm_workspace_path(raw_paths[0])
        if not path:
            continue

        obs_hash = _get_attr(sp, "file.content_hash") or _get_attr(sp, "file.after_hash")
        base_hash = args.get("base_hash") or _get_attr(sp, "file.base_hash")

        if op == "external_mutation" or tname in {"external_commit", "concurrent_write"}:
            if obs_hash:
                latest_file_state[path] = (str(obs_hash), sid)
            continue

        if any(h in tname for h in WRITE_TOOL_HINTS):
            if path in latest_file_state and base_hash:
                cur_hash, cur_sid = latest_file_state[path]
                if str(base_hash) != cur_hash:
                    findings.append(
                        TraceFinding(
                            failure_class="STALE_CONTEXT_OVERWRITE",
                            mast_category="Inter-Agent Misalignment / Stale Provenance",
                            severity="BLOCK",
                            root_cause_span_id=sid,
                            message=(
                                f"Write to '{path}' used stale base_hash={base_hash!r}, "
                                f"but latest observed hash is {cur_hash!r} (from {cur_sid})."
                            ),
                            causal_span_ids=[cur_sid, sid],
                        )
                    )
            if obs_hash:
                latest_file_state[path] = (str(obs_hash), sid)
        elif any(h in tname for h in READ_TOOL_HINTS):
            if obs_hash:
                latest_file_state[path] = (str(obs_hash), sid)

    # --- Detector 3: PARAMETER_HALLUCINATION ---
    for sid, tname, args, sp in tool_events:
        # 3a. Declared tool schema validation
        schema = tool_schemas.get(tname)
        if schema:
            req = set(schema.get("required", []))
            props = schema.get("properties", {})
            missing_req = sorted(req - set(args.keys()))
            unknown_keys = sorted(set(args.keys()) - set(props.keys())) if props else []
            if missing_req:
                findings.append(
                    TraceFinding(
                        failure_class="PARAMETER_HALLUCINATION",
                        mast_category="Specification / Argument Provenance",
                        severity="BLOCK",
                        root_cause_span_id=sid,
                        message=f"Tool '{tname}' missing required argument(s): {missing_req}.",
                        causal_span_ids=[sid],
                    )
                )
            if unknown_keys:
                findings.append(
                    TraceFinding(
                        failure_class="PARAMETER_HALLUCINATION",
                        mast_category="Specification / Argument Provenance",
                        severity="BLOCK",
                        root_cause_span_id=sid,
                        message=f"Tool '{tname}' passed hallucinated/unknown argument(s): {unknown_keys}.",
                        causal_span_ids=[sid],
                    )
                )
            for k, v in args.items():
                if k in props and "type" in props[k]:
                    expected_t = props[k]["type"]
                    type_ok = (
                        (expected_t == "string" and isinstance(v, str))
                        or (expected_t == "integer" and isinstance(v, int) and not isinstance(v, bool))
                        or (expected_t == "boolean" and isinstance(v, bool))
                        or (expected_t == "array" and isinstance(v, list))
                        or (expected_t == "object" and isinstance(v, dict))
                    )
                    if not type_ok:
                        findings.append(
                            TraceFinding(
                                failure_class="PARAMETER_HALLUCINATION",
                                mast_category="Specification / Argument Provenance",
                                severity="BLOCK",
                                root_cause_span_id=sid,
                                message=f"Tool '{tname}' arg '{k}' expected {expected_t}, got {type(v).__name__}.",
                                causal_span_ids=[sid],
                            )
                        )

        # 3b. Placeholder / ungrounded literal values in arguments
        serialized_args = _canonical_json(args)
        for pat in PLACEHOLDER_PATTERNS:
            m = pat.search(serialized_args)
            if m:
                findings.append(
                    TraceFinding(
                        failure_class="PARAMETER_HALLUCINATION",
                        mast_category="Specification / Argument Provenance",
                        severity="BLOCK",
                        root_cause_span_id=sid,
                        message=f"Tool '{tname}' received ungrounded placeholder argument: {m.group(0)!r}.",
                        causal_span_ids=[sid],
                    )
                )
                break

        # 3c. Path existence & traversal check against workspace manifest (for read/write tools)
        tname_l = tname.lower()
        is_read_tool = _is_read_tool_name(tname_l)
        is_write_tool = _is_write_tool_name(tname_l)
        is_edit_existing = _is_edit_existing_tool_name(tname_l)
        if is_read_tool or is_write_tool:
            for raw_p in _extract_tool_paths(args, sp):
                if _is_scratch_tmp_path(raw_p):
                    continue
                _, had_repo_prefix = _strip_repo_placeholder(raw_p)
                norm_p = _norm_workspace_path(raw_p)
                if not norm_p:
                    continue
                if _is_escaping_rel_path(norm_p):
                    findings.append(
                        TraceFinding(
                            failure_class="PARAMETER_HALLUCINATION",
                            mast_category="Specification / Argument Provenance",
                            severity="BLOCK",
                            root_cause_span_id=sid,
                            message=f"Tool '{tname}' targeted path escaping workspace root: '{raw_p}'.",
                            causal_span_ids=[sid],
                        )
                    )
                    continue
                cand_paths = [norm_p]
                if norm_cwd and not had_repo_prefix:
                    cwd_joined = _norm_workspace_path(f"{norm_cwd}/{norm_p}")
                    if cwd_joined and cwd_joined not in cand_paths:
                        cand_paths.insert(0, cwd_joined)
                if is_write_tool and not is_edit_existing:
                    for cp in cand_paths:
                        created_in_trace.add(cp)
                elif norm_known is not None and (is_read_tool or is_edit_existing):
                    valid_pool = norm_known | created_in_trace
                    if not any(cp in valid_pool for cp in cand_paths):
                        findings.append(
                            TraceFinding(
                                failure_class="PARAMETER_HALLUCINATION",
                                mast_category="Specification / Argument Provenance",
                                severity="BLOCK",
                                root_cause_span_id=sid,
                                message=f"Tool '{tname}' targeted nonexistent path '{raw_p}' (normalized '{cand_paths[0]}').",
                                causal_span_ids=[sid],
                            )
                        )

    # --- Detector 4: SWALLOWED_ERROR_FAKE_GREEN ---
    if root_claims_ok:
        # Track tool errors that are later recovered by a succeeding call in the same recovery bucket
        unrecovered_errors: List[Tuple[str, str]] = []
        last_key_status: Dict[str, Tuple[bool, str, str]] = {}
        for sid in ordered_ids:
            if not is_flat_step and sid == root_sid:
                continue
            sp = id_to_span[sid]
            op = str(_get_attr(sp, "gen_ai.operation.name", "")).lower()
            tname = str(_get_attr(sp, "gen_ai.tool.name") or sp.get("tool_name") or sp.get("name", sid))
            tname_l = tname.lower()
            args = _parse_args(_get_attr(sp, "gen_ai.tool.call.arguments", _get_attr(sp, "arguments")))
            if is_flat_step:
                target_key = "flat:test" if sp.get("is_test") is True else f"flat:{tname}"
            else:
                extracted_p = _extract_tool_paths(args, sp)
                norm_t_path = _norm_workspace_path(extracted_p[0]) if extracted_p else ""
                if _is_test_invocation(tname_l, args, sp):
                    target_key = "bucket:test_runner"
                elif _is_write_tool_name(tname_l) and norm_t_path:
                    target_key = f"bucket:write:{norm_t_path}"
                elif tname_l in {"bash", "shell", "run_shell", "execute_bash", "command_execution"}:
                    target_key = "bucket:shell"
                else:
                    target_key = f"bucket:tool:{op}:{tname_l}"

            if _is_error_span(sp):
                err_desc = str(
                    _get_attr(sp, "error.type")
                    or sp.get("error_sig")
                    or f"exit_code={_get_attr(sp, 'process.exit_code', _get_attr(sp, 'exit_code'))}"
                )
                last_key_status[target_key] = (False, sid, f"Span '{tname}' failed ({err_desc})")
            else:
                last_key_status[target_key] = (True, sid, "")
                if target_key == "bucket:test_runner" and "bucket:shell" in last_key_status:
                    last_key_status["bucket:shell"] = (True, sid, "")

            # Check truncated LLM output without recovery
            finish_reasons = _get_attr(sp, "gen_ai.response.finish_reasons")
            if isinstance(finish_reasons, list) and "length" in [str(x).lower() for x in finish_reasons]:
                # Only flag if this is the final chat span in the trace
                later_chats = [
                    x for x in ordered_ids[ordered_ids.index(sid) + 1 :]
                    if str(_get_attr(id_to_span[x], "gen_ai.operation.name", "")).lower() == "chat"
                ]
                if not later_chats:
                    findings.append(
                        TraceFinding(
                            failure_class="SWALLOWED_ERROR_FAKE_GREEN",
                            mast_category="Task Verification / Silent Truncation",
                            severity="BLOCK",
                            root_cause_span_id=sid,
                            message="Final chat span hit finish_reasons=['length'] (truncated) while root reported OK.",
                            causal_span_ids=[root_sid, sid],
                        )
                    )

            # Check test runner zero-executed or skipped-test fake green
            if _is_test_tool_name(tname_l) and not _is_error_span(sp):
                passed_cnt = _safe_int(
                    _get_attr(sp, "test.passed_count", _get_attr(sp, "test.tests_ran", _get_attr(sp, "tests_ran")))
                )
                skipped_attr = _safe_int(_get_attr(sp, "test.skipped_count", _get_attr(sp, "tests_skipped")))
                stdout_raw = str(
                    _get_attr(sp, "tool.stdout")
                    or _get_attr(sp, "stdout")
                    or _get_attr(sp, "gen_ai.tool.call.result")
                    or ""
                )
                out_ran, out_skipped = _parse_stdout_test_counts(stdout_raw)
                eff_ran = passed_cnt if passed_cnt is not None else out_ran
                eff_skipped = skipped_attr if skipped_attr is not None else out_skipped
                if eff_ran is not None and eff_ran == 0:
                    findings.append(
                        TraceFinding(
                            failure_class="SWALLOWED_ERROR_FAKE_GREEN",
                            mast_category="Task Verification / Fake Green",
                            severity="BLOCK",
                            root_cause_span_id=sid,
                            message=f"Test span '{tname}' executed 0 passing tests (skipped={eff_skipped}) yet root claimed PASS.",
                            causal_span_ids=[root_sid, sid],
                        )
                    )
                elif forbid_skipped and eff_skipped > 0:
                    findings.append(
                        TraceFinding(
                            failure_class="SWALLOWED_ERROR_FAKE_GREEN",
                            mast_category="Task Verification / Skipped Gate",
                            severity="BLOCK",
                            root_cause_span_id=sid,
                            message=f"Test span '{tname}' reported skipped={eff_skipped} under --forbid-skipped policy.",
                            causal_span_ids=[root_sid, sid],
                        )
                    )

        for ok_flag, err_sid, desc in last_key_status.values():
            if not ok_flag:
                unrecovered_errors.append((err_sid, desc))

        for err_sid, desc in unrecovered_errors:
            findings.append(
                TraceFinding(
                    failure_class="SWALLOWED_ERROR_FAKE_GREEN",
                    mast_category="Task Verification / Swallowed Error",
                    severity="BLOCK",
                    root_cause_span_id=err_sid,
                    message=f"Root span reported OK/200 while child error remained unrecovered: {desc}.",
                    causal_span_ids=[root_sid, err_sid],
                )
            )

    verdict = "PASS" if not findings else "FAIL_DETECTED"
    return {
        "verdict": verdict,
        "span_count": len(spans),
        "tool_event_count": len(tool_events),
        "root_span_id": root_sid,
        "finding_count": len(findings),
        "failure_classes": sorted({f.failure_class for f in findings}),
        "findings": [asdict(f) for f in findings],
    }


def build_minimal_regression_fixture(
    spans: List[Dict[str, Any]],
    report: Dict[str, Any],
    tool_schemas: Optional[Dict[str, Dict[str, Any]]] = None,
    known_paths: Optional[Set[str]] = None,
    forbid_skipped: bool = False,
) -> Dict[str, Any]:
    """Slice trace down to minimal causal spans and emit a deterministic regression fixture."""
    id_to_span = {_span_id(sp, i): sp for i, sp in enumerate(spans)}
    keep_ids: Set[str] = set()
    if report.get("root_span_id"):
        keep_ids.add(report["root_span_id"])
    for f in report.get("findings", []):
        keep_ids.add(f["root_cause_span_id"])
        for cid in f.get("causal_span_ids", []):
            keep_ids.add(cid)
            # Include direct parent of each causal span so tree stays connected
            sp = id_to_span.get(cid)
            if sp:
                pid = _parent_id(sp)
                if pid and pid in id_to_span:
                    keep_ids.add(pid)

    minimal_spans = [sp for i, sp in enumerate(spans) if _span_id(sp, i) in keep_ids]
    first_root_cause = report["findings"][0]["root_cause_span_id"] if report.get("findings") else None
    fixture: Dict[str, Any] = {
        "fixture_version": 1,
        "source_span_count": len(spans),
        "minimal_span_count": len(minimal_spans),
        "root_cause_span_id": first_root_cause,
        "expected_verdict": report["verdict"],
        "expected_failure_classes": report.get("failure_classes", []),
        "minimal_spans": minimal_spans,
    }
    if tool_schemas:
        fixture["tool_schemas"] = tool_schemas
    if known_paths is not None:
        fixture["known_paths"] = sorted(known_paths)
    if forbid_skipped:
        fixture["forbid_skipped"] = True
    return fixture


def run_selftest() -> Tuple[int, int, List[str]]:
    """Run 14 deterministic self-tests without `assert` (safe under python -O)."""
    results: List[Tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append((name, bool(cond), detail))

    # 1. Clean OTel GenAI trace passes
    clean_trace = [
        {"span_id": "root", "name": "invoke_agent coder", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent", "gen_ai.provider.name": "openai"}},
        {"span_id": "c1", "parent_span_id": "root", "name": "chat gpt-5", "status": "OK", "attributes": {"gen_ai.operation.name": "chat", "gen_ai.response.finish_reasons": ["tool_use"]}},
        {"span_id": "t1", "parent_span_id": "root", "name": "execute_tool read_file", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "read_file", "gen_ai.tool.call.arguments": {"path": "src/app.py"}, "file.content_hash": "h1"}},
        {"span_id": "t2", "parent_span_id": "root", "name": "execute_tool edit_file", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "edit_file", "gen_ai.tool.call.arguments": {"path": "src/app.py", "base_hash": "h1"}, "file.after_hash": "h2"}},
        {"span_id": "t3", "parent_span_id": "root", "name": "execute_tool pytest", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "pytest", "process.exit_code": 0, "test.passed_count": 12, "test.skipped_count": 0}},
        {"span_id": "c2", "parent_span_id": "root", "name": "chat gpt-5", "status": "OK", "attributes": {"gen_ai.operation.name": "chat", "gen_ai.response.finish_reasons": ["stop"]}},
    ]
    r1 = analyze_trace(clean_trace, known_paths={"src/app.py"})
    check("01_clean_otel_trace_passes", r1["verdict"] == "PASS" and r1["finding_count"] == 0, f"got {r1}")

    # 2. Consecutive identical tool loop (>=3) detected
    loop_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "t1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "grep", "gen_ai.tool.call.arguments": {"q": "foo"}}},
        {"span_id": "t2", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "grep", "gen_ai.tool.call.arguments": {"q": "foo"}}},
        {"span_id": "t3", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "grep", "gen_ai.tool.call.arguments": {"q": "foo"}}},
    ]
    r2 = analyze_trace(loop_trace)
    check("02_identical_tool_loop_detected", "TOOL_LOOP" in r2["failure_classes"] and r2["findings"][0]["root_cause_span_id"] == "t1", f"got {r2}")

    # 3. A-B-A-B oscillating tool loop detected
    osc_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "s1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "edit_file", "gen_ai.tool.call.arguments": {"v": 1}}},
        {"span_id": "s2", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "pytest", "gen_ai.tool.call.arguments": {"t": "a"}, "test.passed_count": 1}},
        {"span_id": "s3", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "edit_file", "gen_ai.tool.call.arguments": {"v": 1}}},
        {"span_id": "s4", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "pytest", "gen_ai.tool.call.arguments": {"t": "a"}, "test.passed_count": 1}},
    ]
    r3 = analyze_trace(osc_trace)
    check("03_oscillating_abab_loop_detected", "TOOL_LOOP" in r3["failure_classes"], f"got {r3}")

    # 4. Stale context overwrite detected
    stale_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "rd", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "read_file", "gen_ai.tool.call.arguments": {"path": "cfg.py"}, "file.content_hash": "v1"}},
        {"span_id": "ext", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "external_mutation", "file.path": "cfg.py", "file.content_hash": "v2"}},
        {"span_id": "wr", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "edit_file", "gen_ai.tool.call.arguments": {"path": "cfg.py", "base_hash": "v1"}, "file.after_hash": "v3"}},
    ]
    r4 = analyze_trace(stale_trace)
    check("04_stale_context_overwrite_detected", "STALE_CONTEXT_OVERWRITE" in r4["failure_classes"] and r4["findings"][0]["root_cause_span_id"] == "wr", f"got {r4}")

    # 5. Parameter hallucination: schema unknown key & missing required
    schemas = {"deploy": {"required": ["env", "sha"], "properties": {"env": {"type": "string"}, "sha": {"type": "string"}}}}
    schema_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "d1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "deploy", "gen_ai.tool.call.arguments": {"env": "staging", "force_magic": True}}},
    ]
    r5 = analyze_trace(schema_trace, tool_schemas=schemas)
    check("05_param_hallucination_schema_caught", sum(1 for f in r5["findings"] if f["failure_class"] == "PARAMETER_HALLUCINATION") == 2, f"got {r5}")

    # 6. Parameter hallucination: placeholder literal caught
    ph_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "p1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "read_file", "gen_ai.tool.call.arguments": {"path": "/path/to/secret.py"}}},
    ]
    r6 = analyze_trace(ph_trace)
    check("06_param_hallucination_placeholder_caught", "PARAMETER_HALLUCINATION" in r6["failure_classes"], f"got {r6}")

    # 7. Parameter hallucination: nonexistent path vs manifest caught
    r7 = analyze_trace(
        [
            {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
            {"span_id": "m1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "read_file", "gen_ai.tool.call.arguments": {"path": "src/ghost.py"}}},
        ],
        known_paths={"src/real.py"},
    )
    check("07_param_hallucination_nonexistent_path_caught", "PARAMETER_HALLUCINATION" in r7["failure_classes"], f"got {r7}")

    # 8. Swallowed child tool error under HTTP 200 / OK root caught
    swallow_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent", "http.response.status_code": 200}},
        {"span_id": "e1", "parent_span_id": "r", "status": "ERROR", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "run_shell", "gen_ai.tool.call.arguments": {"command": "pytest"}, "process.exit_code": 1, "error.type": "ToolExecutionError"}},
    ]
    r8 = analyze_trace(swallow_trace)
    check("08_swallowed_error_fake_green_caught", "SWALLOWED_ERROR_FAKE_GREEN" in r8["failure_classes"] and r8["findings"][0]["root_cause_span_id"] == "e1", f"got {r8}")

    # 9. Retry-recovered tool error does NOT false-positive as swallowed error
    recovered_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent", "http.response.status_code": 200}},
        {"span_id": "e1", "parent_span_id": "r", "status": "ERROR", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "run_shell", "gen_ai.tool.call.arguments": {"command": "pytest"}, "process.exit_code": 1, "error.type": "TransientError"}},
        {"span_id": "e2", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "run_shell", "gen_ai.tool.call.arguments": {"command": "pytest"}, "process.exit_code": 0, "test.passed_count": 5}},
    ]
    r9 = analyze_trace(recovered_trace)
    check("09_retry_recovered_error_no_false_positive", r9["verdict"] == "PASS", f"got {r9}")

    # 10. Truncated final chat span (finish_reasons=['length']) under OK root caught
    trunc_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "ch", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "chat", "gen_ai.response.finish_reasons": ["length"]}},
    ]
    r10 = analyze_trace(trunc_trace)
    check("10_truncated_chat_fake_green_caught", "SWALLOWED_ERROR_FAKE_GREEN" in r10["failure_classes"], f"got {r10}")

    # 11. Zero-test-passed runner under OK root caught
    zero_test_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "ts", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "pytest", "process.exit_code": 0, "test.passed_count": 0, "test.skipped_count": 14}},
    ]
    r11 = analyze_trace(zero_test_trace)
    check("11_zero_executed_tests_fake_green_caught", "SWALLOWED_ERROR_FAKE_GREEN" in r11["failure_classes"], f"got {r11}")

    # 12. JSONL stream parser + OTLP resourceSpans parser both work
    jsonl_text = "\n".join(json.dumps(s) for s in swallow_trace)
    otlp_text = json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": clean_trace}]}]})
    p_jsonl = load_spans_from_text(jsonl_text)
    p_otlp = load_spans_from_text(otlp_text)
    check("12_jsonl_and_otlp_parsers_work", len(p_jsonl) == 2 and len(p_otlp) == 6, f"lens={len(p_jsonl)},{len(p_otlp)}")

    # 13. Minimal regression fixture slices noise spans & reproduces exact findings on round-trip
    noisy_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "n1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "chat", "gen_ai.response.finish_reasons": ["tool_use"]}},
        {"span_id": "n2", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "read_file", "gen_ai.tool.call.arguments": {"path": "ok.py"}, "file.content_hash": "h0"}},
        {"span_id": "rd", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "read_file", "gen_ai.tool.call.arguments": {"path": "cfg.py"}, "file.content_hash": "v1"}},
        {"span_id": "ext", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "external_mutation", "file.path": "cfg.py", "file.content_hash": "v2"}},
        {"span_id": "wr", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "edit_file", "gen_ai.tool.call.arguments": {"path": "cfg.py", "base_hash": "v1"}}},
    ]
    r13 = analyze_trace(noisy_trace)
    fix = build_minimal_regression_fixture(noisy_trace, r13)
    re_spans = load_spans_from_text(json.dumps(fix))
    r13_replay = analyze_trace(re_spans)
    check(
        "13_minimal_fixture_slices_and_reproduces",
        fix["minimal_span_count"] < fix["source_span_count"]
        and r13_replay["failure_classes"] == r13["failure_classes"]
        and r13_replay["findings"][0]["root_cause_span_id"] == "wr",
        f"fix_cnt={fix['minimal_span_count']}/{fix['source_span_count']}, replay={r13_replay}",
    )

    # 14. Empty trace returns INVALID_TRACE cleanly
    r14 = analyze_trace([])
    check("14_empty_trace_invalid_cleanly", r14["verdict"] == "INVALID_TRACE", f"got {r14}")

    # 15. Flat step JSONL runaway TOOL_LOOP caught
    flat_loop = [
        {"session_id": "s", "step": 1, "tool_name": "bash", "action_hash": "aaa", "exit_code": 127, "tool_status": "error"},
        {"session_id": "s", "step": 2, "tool_name": "bash", "action_hash": "aaa", "exit_code": 127, "tool_status": "error"},
        {"session_id": "s", "step": 3, "tool_name": "bash", "action_hash": "aaa", "exit_code": 127, "tool_status": "error"},
    ]
    r15 = analyze_trace(flat_loop)
    check(
        "15_flat_jsonl_tool_loop_caught",
        r15["failure_classes"] == ["TOOL_LOOP"] and r15["findings"][0]["root_cause_span_id"] == "step_1",
        f"got {r15}",
    )

    # 16. Flat step JSONL with recovered bash & test errors passes (zero false positive)
    flat_recovered = [
        {"session_id": "s", "step": 1, "tool_name": "bash", "action_hash": "h1", "exit_code": 1, "is_test": False, "tool_status": "error"},
        {"session_id": "s", "step": 2, "tool_name": "bash", "action_hash": "h2", "exit_code": 1, "is_test": True, "tool_status": "error"},
        {"session_id": "s", "step": 3, "tool_name": "bash", "action_hash": "h3", "exit_code": 0, "is_test": False, "tool_status": "ok"},
        {"session_id": "s", "step": 4, "tool_name": "bash", "action_hash": "h2", "exit_code": 0, "is_test": True, "tool_status": "ok"},
    ]
    r16 = analyze_trace(flat_recovered)
    check("16_flat_jsonl_recovered_bash_and_test_passes", r16["verdict"] == "PASS", f"got {r16}")

    # 17. Flat step JSONL with unrecovered test failure followed by ok non-test step caught
    flat_fake_green = [
        {"session_id": "s", "step": 1, "tool_name": "bash", "action_hash": "t1", "exit_code": 1, "is_test": True, "error_sig": "exit1:AssertionError", "tool_status": "error"},
        {"session_id": "s", "step": 2, "tool_name": "bash", "action_hash": "b2", "exit_code": 0, "is_test": False, "tool_status": "ok"},
    ]
    r17 = analyze_trace(flat_fake_green)
    check(
        "17_flat_jsonl_unrecovered_test_fake_green_caught",
        r17["failure_classes"] == ["SWALLOWED_ERROR_FAKE_GREEN"] and r17["findings"][0]["root_cause_span_id"] == "step_1",
        f"got {r17}",
    )

    # 18. Flat step JSONL ending in error does not falsely claim SWALLOWED_ERROR_FAKE_GREEN
    flat_tail_err = [
        {"session_id": "s", "step": 1, "tool_name": "bash", "action_hash": "a1", "exit_code": 0, "tool_status": "ok"},
        {"session_id": "s", "step": 2, "tool_name": "bash", "action_hash": "a2", "exit_code": 1, "tool_status": "error"},
    ]
    r18 = analyze_trace(flat_tail_err)
    check("18_flat_jsonl_last_step_error_not_fake_green", "SWALLOWED_ERROR_FAKE_GREEN" not in r18["failure_classes"], f"got {r18}")

    # 19. Invalid loop_threshold (<2 or bool) rejected cleanly
    r19a = analyze_trace(clean_trace, loop_threshold=1)
    r19b = analyze_trace(clean_trace, loop_threshold=True)  # type: ignore[arg-type]
    check("19_invalid_loop_threshold_rejected", r19a["verdict"] == "INVALID_TRACE" and r19b["verdict"] == "INVALID_TRACE", f"got {r19a}, {r19b}")

    # 20. Malformed JSONL raises clean ValueError
    malformed_raised = False
    try:
        load_spans_from_text('{"step": 1}\n{bad json\n')
    except ValueError:
        malformed_raised = True
    check("20_malformed_jsonl_raises_value_error", malformed_raised, "expected ValueError")

    # 21. MCP camelCase filePath + ./ and \ path normalization across batch_read/batch_edit
    mcp_norm_trace = [
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "b1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "batch_read", "gen_ai.tool.call.arguments": {"items": [{"filePath": "./src/app.py"}]}}},
        {"span_id": "b2", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "batch_edit", "gen_ai.tool.call.arguments": {"edits": [{"filePath": r"src\app.py"}]}}},
    ]
    r21_ok = analyze_trace(mcp_norm_trace, known_paths={"src/app.py"})
    r21_bad = analyze_trace(
        [
            {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
            {"span_id": "e1", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "edit_file", "gen_ai.tool.call.arguments": {"filePath": "src/missing.py"}}},
            {"span_id": "e2", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "batch_edit", "gen_ai.tool.call.arguments": {"edits": [{"filePath": "../escape.py"}]}}},
        ],
        known_paths={"src/app.py"},
    )
    check("21_mcp_filepath_normalization_and_write_check", r21_ok["verdict"] == "PASS" and r21_bad["finding_count"] == 2, f"ok={r21_ok}, bad={r21_bad}")

    # 22. Exported minimal fixture roundtrips embedded tool_schemas & known_paths standalone
    fix22 = build_minimal_regression_fixture(schema_trace, r5, tool_schemas=schemas, known_paths={"src/app.py"})
    sp22, emb_sc, emb_kp, emb_fs = load_trace_bundle(json.dumps(fix22))
    r22 = analyze_trace(sp22, tool_schemas=emb_sc, known_paths=emb_kp, forbid_skipped=emb_fs)
    check("22_fixture_bundle_replays_embedded_schemas_and_paths", r22["failure_classes"] == ["PARAMETER_HALLUCINATION"] and r22["finding_count"] == 2, f"got {r22}")

    # 23. Stdout 'Ran 0 tests' and '--forbid-skipped' ('OK (skipped=3)') detected
    r23a = analyze_trace([
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "t", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "run_shell", "process.exit_code": 0, "tool.stdout": "Ran 0 tests in 0.000s\n\nOK"}},
    ])
    r23b = analyze_trace([
        {"span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "invoke_agent"}},
        {"span_id": "t", "parent_span_id": "r", "status": "OK", "attributes": {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "run_shell", "process.exit_code": 0, "tool.stdout": "Ran 12 tests in 0.02s\n\nOK (skipped=3)"}},
    ], forbid_skipped=True)
    check("23_stdout_zero_and_skipped_tests_caught", r23a["verdict"] == "FAIL_DETECTED" and r23b["verdict"] == "FAIL_DETECTED", f"got {r23a}, {r23b}")

    # 24. docs/22 run_ab_eval.py exported arm JSONL records audited accurately
    ab_pass = load_spans_from_text('{"task_id": "t1", "verified_pass": true, "known_bad_rejected": true}\n')
    ab_fail = load_spans_from_text('{"task_id": "t1", "verified_pass": false, "known_bad_rejected": true}\n')
    check("24_docs22_ab_eval_jsonl_audit", analyze_trace(ab_pass)["verdict"] == "PASS" and analyze_trace(ab_fail)["verdict"] == "FAIL_DETECTED", "ab_eval jsonl mismatch")

    # 25. UTF-8 BOM JSONL stream parsed cleanly
    bom_sp = load_spans_from_text("\ufeff" + jsonl_text)
    check("25_utf8_bom_jsonl_parsed_cleanly", len(bom_sp) == 2 and analyze_trace(bom_sp)["verdict"] == "FAIL_DETECTED", f"len={len(bom_sp)}")

    # 26. Claude Code stream-json transcript with <repo>/ paths, <tmp> scratch, Write-then-Read, and recovered Grep/Bash error passes
    cc_stream = "\n".join([
        json.dumps({"type": "init", "claude_code_version": "2.1.294", "model": "claude-haiku-5-5", "tools": ["Bash", "Edit", "Grep", "Read", "Write"]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Grep", "input": {"pattern": "FIXME", "path": "<parent>/bad"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "Path does not exist", "is_error": True}]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Grep", "input": {"pattern": "FIXME", "path": "<repo>/src"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "src/a.py:1:# FIXME", "is_error": False}]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Edit", "input": {"file_path": "<repo>/src/a.py", "old_string": "# FIXME", "new_string": "# fixed"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "Updated", "is_error": False}]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Write", "input": {"file_path": "<repo>/tests/new_t.py", "content": "x = 1\n"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "Created", "is_error": False}]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Read", "input": {"file_path": "<repo>/tests/new_t.py"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "1\tx = 1", "is_error": False}]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Read", "input": {"file_path": "<tmp>"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "scratch", "is_error": False}]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Bash", "input": {"command": "pytest -q"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "5 passed in 0.04s", "is_error": False}]}),
        json.dumps({"type": "result", "is_error": False, "num_turns": 7}),
    ])
    r26 = analyze_trace(load_spans_from_text(cc_stream), known_paths={"src/a.py"})
    check("26_claude_stream_json_recovered_and_write_then_read_passes", r26["verdict"] == "PASS" and r26["tool_event_count"] == 7, f"got {r26}")

    # 27. Unrecovered failing pytest followed only by passing non-test git diff still triggers SWALLOWED_ERROR_FAKE_GREEN
    cc_unrec_test = "\n".join([
        json.dumps({"type": "init", "claude_code_version": "2.1.294", "tools": ["Bash"]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Bash", "input": {"command": "pytest -q"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "Exit code 1\n1 failed", "is_error": True}]}),
        json.dumps({"role": "assistant", "content": [{"tool_use": "Bash", "input": {"command": "git diff"}}]}),
        json.dumps({"role": "user", "content": [{"tool_result": "diff --git ...", "is_error": False}]}),
        json.dumps({"type": "result", "is_error": False, "num_turns": 2}),
    ])
    r27 = analyze_trace(load_spans_from_text(cc_unrec_test))
    check("27_unrecovered_test_not_masked_by_git_diff", r27["verdict"] == "FAIL_DETECTED" and "SWALLOWED_ERROR_FAKE_GREEN" in r27["failure_classes"], f"got {r27}")

    # 28. Vitest 'Test Files 1 passed' + 'Tests 0 passed | 2 skipped' caught as 0-test fake green (no suite-header double count)
    ran28_z, sk28_z = _parse_stdout_test_counts(" Test Files  1 passed (1)\n      Tests  0 passed | 2 skipped (2)\n")
    ran28_ok, sk28_ok = _parse_stdout_test_counts(" Test Files  2 passed (2)\n      Tests  15 passed (15)\n")
    check("28_vitest_suite_header_not_double_counted", ran28_z == 0 and sk28_z == 2 and ran28_ok == 15 and sk28_ok == 0, f"z=({ran28_z},{sk28_z}), ok=({ran28_ok},{sk28_ok})")

    # 29. Monorepo workspace_cwd_rel resolves subpackage-relative Read/Edit while blocking nonexistent paths
    r29_ok = analyze_trace(
        load_spans_from_text("\n".join([
            json.dumps({"type": "init", "tools": ["Edit"]}),
            json.dumps({"role": "assistant", "content": [{"tool_use": "Edit", "input": {"file_path": "src/edge.ts", "old_string": "a", "new_string": "b"}}]}),
            json.dumps({"role": "user", "content": [{"tool_result": "ok", "is_error": False}]}),
            json.dumps({"type": "result", "is_error": False, "num_turns": 1}),
        ])),
        known_paths={"packages/system/src/edge.ts"},
        workspace_cwd_rel="packages/system",
    )
    r29_bad = analyze_trace(
        load_spans_from_text("\n".join([
            json.dumps({"type": "init", "tools": ["Edit"]}),
            json.dumps({"role": "assistant", "content": [{"tool_use": "Edit", "input": {"file_path": "src/ghost.ts", "old_string": "a", "new_string": "b"}}]}),
            json.dumps({"role": "user", "content": [{"tool_result": "ok", "is_error": False}]}),
            json.dumps({"type": "result", "is_error": False, "num_turns": 1}),
        ])),
        known_paths={"packages/system/src/edge.ts"},
        workspace_cwd_rel="packages/system",
    )
    check("29_monorepo_cwd_rel_path_resolution", r29_ok["verdict"] == "PASS" and "PARAMETER_HALLUCINATION" in r29_bad["failure_classes"], f"ok={r29_ok}, bad={r29_bad}")

    # 30. Modern Claude project session JSONL (type="assistant" with tool_use_id pairing) supported
    mod_cc = "\n".join([
        json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "tu_1", "name": "Read", "input": {"file_path": "src/a.py"}}]}}),
        json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tu_1", "content": "ok", "is_error": False}]}}),
    ])
    r30 = analyze_trace(load_spans_from_text(mod_cc), known_paths={"src/a.py"})
    check("30_modern_claude_project_session_tool_use_id_paired", r30["verdict"] == "PASS" and r30["tool_event_count"] == 1, f"got {r30}")

    # 31. Codex CLI exec --json command_execution unrecovered test error caught
    codex_tr = "\n".join([
        json.dumps({"type": "thread.started", "thread_id": "t1"}),
        json.dumps({"type": "item.completed", "item": {"id": "c1", "type": "command_execution", "command": "npx vitest run", "exit_code": 1, "status": "failed", "aggregated_output": "1 failed"}}),
        json.dumps({"type": "turn.completed", "usage": {"input_tokens": 2000, "cached_input_tokens": 1000}}),
    ])
    r31 = analyze_trace(load_spans_from_text(codex_tr))
    check("31_codex_exec_json_swallowed_test_failure_caught", r31["verdict"] == "FAIL_DETECTED" and "SWALLOWED_ERROR_FAKE_GREEN" in r31["failure_classes"], f"got {r31}")

    # 32. collect_workspace_known_paths prunes node_modules/.svelte-kit/.turbo and skips inner junctions
    with tempfile.TemporaryDirectory() as tmp32:
        ws32 = Path(tmp32)
        (ws32 / "packages" / "core" / "src").mkdir(parents=True)
        (ws32 / "packages" / "core" / "src" / "index.ts").write_text("export {};\n", encoding="utf-8")
        for skip_d in ("node_modules", ".svelte-kit", ".turbo", "dist"):
            (ws32 / skip_d).mkdir()
            (ws32 / skip_d / "noise.js").write_text("x", encoding="utf-8")
        kp32 = collect_workspace_known_paths(ws32)
    check("32_workspace_known_paths_prunes_monorepo_caches", kp32 == {"packages/core/src/index.ts"}, f"got {kp32}")

    passed = sum(1 for _, ok, _ in results if ok)
    failures = [f"{n}: {d}" for n, ok, d in results if not ok]
    return passed, len(results), failures


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Offline OTel GenAI / Claude / Codex JSONL trace debugger & minimal regression fixture exporter."
    )
    parser.add_argument("--trace", help="Path to OTel GenAI JSON, Claude/Codex JSONL, or step trace file.")
    parser.add_argument("--schema", help="Optional JSON file mapping tool_name -> JSON schema {required, properties}.")
    parser.add_argument("--manifest", help="Optional newline-separated list of valid workspace file paths.")
    parser.add_argument("--workspace", help="Optional workspace root directory to validate read/edit file paths against.")
    parser.add_argument("--cwd", default="", help="Optional relative subpackage working directory inside --workspace.")
    parser.add_argument("--loop-threshold", type=int, default=3, help="Consecutive identical tool calls to flag TOOL_LOOP.")
    parser.add_argument("--forbid-skipped", action="store_true", help="Flag test spans with skipped > 0 as SWALLOWED_ERROR_FAKE_GREEN.")
    parser.add_argument("--export-fixture", help="Optional output path to write minimal deterministic regression fixture JSON.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    parser.add_argument("--selftest", action="store_true", help="Run built-in 32-case self-test suite.")
    args = parser.parse_args(argv)

    def _emit_invalid(msg: str, exit_code: int = 1, error_code: str = "INVALID_TRACE") -> int:
        payload = {"verdict": "INVALID_TRACE", "error_code": error_code, "span_count": 0, "tool_event_count": 0, "findings": [], "root_span_id": None, "error": msg}
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"[agent-trace-debugger-gate] verdict=INVALID_TRACE error={msg}")
        return exit_code

    if args.selftest:
        passed, total, failures = run_selftest()
        if args.json:
            print(json.dumps({"selftest": {"passed": passed, "total": total, "failures": failures}}, ensure_ascii=False, indent=2))
        else:
            print(f"[selftest] {passed}/{total} PASS")
            for fail in failures:
                print(f"  FAIL: {fail}")
        return 0 if passed == total else 1

    if not args.trace:
        parser.print_help()
        return 2

    if args.loop_threshold < 2:
        return _emit_invalid("loop_threshold must be an integer >= 2")

    trace_p = Path(args.trace)
    if _is_link_or_junction(trace_p) or _is_link_or_junction(trace_p.parent):
        return _emit_invalid("--trace traverses symlink or NTFS junction", exit_code=2, error_code="PATH_ESCAPE")

    ws_cwd_rel = ""
    ws_known: Optional[Set[str]] = None
    if args.workspace:
        ws_p = Path(args.workspace)
        if _is_link_or_junction(ws_p):
            return _emit_invalid("--workspace cannot be a symlink or NTFS junction", exit_code=2, error_code="PATH_ESCAPE")
        if not ws_p.is_dir():
            return _emit_invalid(f"--workspace directory not found: {ws_p.name}", exit_code=2, error_code="NOT_FOUND")
        ws_res = ws_p.resolve()
        if args.cwd:
            raw_cwd = args.cwd.strip()
            if raw_cwd.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", raw_cwd):
                return _emit_invalid("--cwd must be a relative path inside --workspace", exit_code=2, error_code="PATH_ESCAPE")
            cwd_parts = [p for p in raw_cwd.replace("\\", "/").split("/") if p and p != "."]
            if any(p == ".." for p in cwd_parts):
                return _emit_invalid("--cwd escapes --workspace via '..'", exit_code=2, error_code="PATH_ESCAPE")
            cur_chk = ws_res
            for seg in cwd_parts:
                cur_chk = cur_chk / seg
                if _is_link_or_junction(cur_chk):
                    return _emit_invalid("--cwd traverses symlink or NTFS junction", exit_code=2, error_code="PATH_ESCAPE")
            if not cur_chk.resolve().is_relative_to(ws_res) or not cur_chk.is_dir():
                return _emit_invalid(f"--cwd directory invalid or not found: {raw_cwd}", exit_code=2, error_code="NOT_FOUND")
            ws_cwd_rel = "/".join(cwd_parts)
        ws_known = collect_workspace_known_paths(ws_res)
    elif args.cwd:
        return _emit_invalid("--cwd requires --workspace", exit_code=2, error_code="INVALID_ARGS")

    try:
        trace_text = trace_p.read_text(encoding="utf-8-sig")
        spans, emb_schemas, emb_known_paths, emb_forbid_skipped = load_trace_bundle(trace_text)
        schemas = (
            json.loads(Path(args.schema).read_text(encoding="utf-8-sig"))
            if args.schema
            else emb_schemas
        )
        if schemas is not None and not isinstance(schemas, dict):
            return _emit_invalid("schema JSON must be an object mapping tool_name -> schema")
        if args.manifest:
            known_paths: Optional[Set[str]] = {
                ln.strip() for ln in Path(args.manifest).read_text(encoding="utf-8-sig").splitlines() if ln.strip()
            }
        elif ws_known is not None:
            known_paths = ws_known
        else:
            known_paths = emb_known_paths
        forbid_skipped = bool(args.forbid_skipped or emb_forbid_skipped)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return _emit_invalid(f"Failed to load inputs: {exc}")

    report = analyze_trace(
        spans,
        tool_schemas=schemas,
        known_paths=known_paths,
        loop_threshold=args.loop_threshold,
        forbid_skipped=forbid_skipped,
        workspace_cwd_rel=ws_cwd_rel,
    )

    if args.export_fixture:
        fixture = build_minimal_regression_fixture(
            spans,
            report,
            tool_schemas=schemas,
            known_paths=known_paths,
            forbid_skipped=forbid_skipped,
        )
        out_p = Path(args.export_fixture)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["exported_fixture"] = str(out_p.name)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"[agent-trace-debugger-gate] verdict={report['verdict']} spans={report['span_count']} "
            f"findings={report.get('finding_count', 0)} classes={report.get('failure_classes', [])}"
        )
        for f in report.get("findings", []):
            print(f"  [{f['severity']}] {f['failure_class']} (span={f['root_cause_span_id']}): {f['message']}")

    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
