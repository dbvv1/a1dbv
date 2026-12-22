#!/usr/bin/env python3
"""Offline Prompt Caching prefix-stability auditor and cross-provider cost calculator.

Pure Python 3 standard library. No external network calls or third-party dependencies.
Verifies:
  1. Multi-turn Agent JSONL request traces (Anthropic Messages, OpenAI Chat/Responses,
     Gemini systemInstruction, and MCP tool schemas) for silent prefix-invalidation antipatterns.
  2. Closed-form cross-provider prompt caching cost multipliers, breakeven turn counts,
     TTL trade-offs (5m vs 1h, 30m vs 12h), and hit-rate sensitivity (45.21% vs 80.41% vs 100%).
  3. 18 deterministic self-tests covering positive, negative, boundary, and malformed inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


# Provider minimum prefix token thresholds (verified 2026-11/12 public docs & Straitly/Requesty).
PROVIDER_MIN_PREFIX_TOKENS: dict[str, int] = {
    "anthropic": 512,
    "openai": 1024,
    "google": 4096,
    "gemini": 4096,
    "deepseek": 64,
}

# Gemini 4 Interactions API trailing recompute window (Requesty 2026-12-04).
GEMINI_TRAILING_RECOMPUTE_TOKENS = 2050

# Patterns indicating dynamic timestamps injected into static system/prefix text.
TIMESTAMP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b"),
    re.compile(r"(?i)\b(?:current[_\s-]?time|timestamp|utc[_\s-]?time)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bnow\s*[:=]\s*(?:20\d{2}-\d{2}-\d{2}|\d{1,2}:\d{2}|1[6-9]\d{8}(?:\d{3})?)\S*"),
    re.compile(r"(?i)(?:\b(?:epoch|unix|ts|timestamp|time|now)\s*[:=]\s*1[6-9]\d{8}(?:\d{3})?\b|\b1[6-9]\d{11}\b)"),
)


@dataclass(frozen=True)
class ProviderProfile:
    key: str
    label: str
    provider: str
    write_mult: float
    read_mult: float
    min_prefix_tokens: int
    ttl_note: str
    base_input_usd_per_m: float


PROVIDER_PROFILES: tuple[ProviderProfile, ...] = (
    ProviderProfile(
        key="deepseek_v41_flash_offpeak",
        label="DeepSeek V4.1 Flash (off-peak disk)",
        provider="deepseek",
        write_mult=1.0,
        read_mult=0.02,
        min_prefix_tokens=64,
        ttl_note="best-effort disk",
        base_input_usd_per_m=0.15,
    ),
    ProviderProfile(
        key="google_gemini4_neon_implicit",
        label="Google Gemini 4 Neon (implicit)",
        provider="google",
        write_mult=1.0,
        read_mult=0.05,
        min_prefix_tokens=4096,
        ttl_note="implicit auto",
        base_input_usd_per_m=3.00,
    ),
    ProviderProfile(
        key="google_gemini4_hydrogen_implicit",
        label="Google Gemini 4 Hydrogen (implicit)",
        provider="google",
        write_mult=1.0,
        read_mult=0.05,
        min_prefix_tokens=4096,
        ttl_note="implicit auto",
        base_input_usd_per_m=1.50,
    ),
    ProviderProfile(
        key="anthropic_fable52_5m",
        label="Anthropic Fable 5.2 (5m TTL)",
        provider="anthropic",
        write_mult=1.25,
        read_mult=0.025,
        min_prefix_tokens=512,
        ttl_note="5m rolling",
        base_input_usd_per_m=1.00,
    ),
    ProviderProfile(
        key="anthropic_sonnet55_5m",
        label="Anthropic Sonnet 5.5 (5m TTL)",
        provider="anthropic",
        write_mult=1.25,
        read_mult=0.05,
        min_prefix_tokens=512,
        ttl_note="5m rolling",
        base_input_usd_per_m=2.00,
    ),
    ProviderProfile(
        key="anthropic_sonnet55_1h",
        label="Anthropic Sonnet 5.5 (1h TTL)",
        provider="anthropic",
        write_mult=2.0,
        read_mult=0.05,
        min_prefix_tokens=512,
        ttl_note="1h TTL",
        base_input_usd_per_m=2.00,
    ),
    ProviderProfile(
        key="openai_gpt61_sol_30m",
        label="OpenAI GPT-6.1 Sol (30m default)",
        provider="openai",
        write_mult=1.25,
        read_mult=0.05,
        min_prefix_tokens=1024,
        ttl_note="30m default",
        base_input_usd_per_m=2.00,
    ),
    ProviderProfile(
        key="openai_gpt61_sol_12h",
        label="OpenAI GPT-6.1 Sol (12h Responses)",
        provider="openai",
        write_mult=2.5,
        read_mult=0.05,
        min_prefix_tokens=1024,
        ttl_note="12h Responses",
        base_input_usd_per_m=2.00,
    ),
)


@dataclass
class AuditFinding:
    code: str
    severity: str  # HIGH | MEDIUM
    turn: int
    message: str


def compute_prefix_multiplier(
    turns: int,
    write_mult: float,
    read_mult: float,
    hit_rate: float = 1.0,
) -> dict[str, float]:
    """Compute cumulative prefix cost multiplier vs 1x single uncached turn and savings %.

    Formula for k turns (1 initial write + k-1 subsequent turns with hit_rate h):
      total_units = write_mult + (k - 1) * (hit_rate * read_mult + (1 - hit_rate) * 1.0)
      uncached_units = k
    """
    if turns < 1:
        raise ValueError("turns must be >= 1")
    if not (0.0 <= hit_rate <= 1.0):
        raise ValueError("hit_rate must be within [0.0, 1.0]")
    if write_mult < 0.0 or read_mult < 0.0:
        raise ValueError("multipliers must be non-negative")

    subsequent_unit = hit_rate * read_mult + (1.0 - hit_rate) * 1.0
    total_units = write_mult + (turns - 1) * subsequent_unit
    uncached_units = float(turns)
    savings_pct = (1.0 - (total_units / uncached_units)) * 100.0
    return {
        "turns": turns,
        "uncached_units": round(uncached_units, 4),
        "cached_units": round(total_units, 4),
        "effective_ratio": round(total_units / uncached_units, 6),
        "savings_pct": round(savings_pct, 2),
    }


def compute_breakeven_turns(
    write_mult: float,
    read_mult: float,
    hit_rate: float = 1.0,
) -> int | None:
    """Smallest integer k >= 2 where cumulative cached prefix cost < uncached k.

    Returns None when caching can never break even (e.g., hit_rate == 0 or read_mult >= 1).
    """
    if not (0.0 <= hit_rate <= 1.0):
        raise ValueError("hit_rate must be within [0.0, 1.0]")
    per_turn_saving = hit_rate * (1.0 - read_mult)
    if per_turn_saving <= 0.0:
        return None
    if write_mult <= 1.0:
        return 2
    # Need write_mult + (k - 1) * (1 - per_turn_saving) < k
    # => write_mult - 1 < (k - 1) * per_turn_saving
    # => k > 1 + (write_mult - 1) / per_turn_saving
    raw_k = 1.0 + (write_mult - 1.0) / per_turn_saving
    return int(math.floor(raw_k)) + 1


def compute_session_cost(
    prefix_tokens: int,
    new_tokens_per_turn: int,
    turns: int,
    base_input_usd_per_m: float,
    write_mult: float,
    read_mult: float,
    hit_rate: float = 1.0,
    rewrite_every_turn: bool = False,
) -> dict[str, float]:
    """Compute uncached vs cached input token equivalents and USD cost for a multi-turn session."""
    if turns < 1 or prefix_tokens < 0 or new_tokens_per_turn < 0:
        raise ValueError("Invalid token or turn count")
    if not (0.0 <= hit_rate <= 1.0):
        raise ValueError("hit_rate must be within [0.0, 1.0]")

    uncached_tokens = turns * (prefix_tokens + new_tokens_per_turn)
    if rewrite_every_turn:
        effective_cached_tokens = turns * (prefix_tokens * write_mult + new_tokens_per_turn)
    else:
        subsequent_mult = hit_rate * read_mult + (1.0 - hit_rate) * 1.0
        effective_cached_tokens = (
            prefix_tokens * write_mult
            + (turns - 1) * prefix_tokens * subsequent_mult
            + turns * new_tokens_per_turn
        )

    uncached_usd = (uncached_tokens / 1_000_000.0) * base_input_usd_per_m
    cached_usd = (effective_cached_tokens / 1_000_000.0) * base_input_usd_per_m
    savings_pct = ((uncached_usd - cached_usd) / uncached_usd * 100.0) if uncached_usd > 0 else 0.0
    return {
        "uncached_tokens": uncached_tokens,
        "effective_cached_tokens": round(effective_cached_tokens, 2),
        "uncached_usd": round(uncached_usd, 4),
        "cached_usd": round(cached_usd, 4),
        "savings_usd": round(uncached_usd - cached_usd, 4),
        "savings_pct": round(savings_pct, 2),
    }


def compute_gemini_max_cacheable_share(request_tokens: int) -> float:
    """Gemini 4 Interactions API trailing 2,050-token recompute window share."""
    if request_tokens <= 0:
        raise ValueError("request_tokens must be > 0")
    if request_tokens <= GEMINI_TRAILING_RECOMPUTE_TOKENS:
        return 0.0
    return round((request_tokens - GEMINI_TRAILING_RECOMPUTE_TOKENS) / request_tokens, 5)


def compute_aggregate_batch_cost(
    total_input_tokens: int,
    base_input_usd_per_m: float,
    read_mult: float,
    hit_rate: float,
) -> dict[str, float]:
    """Implicit-cache aggregate bill (e.g. Requesty 40M-token Hydrogen worked example, w=1.0)."""
    if total_input_tokens < 0 or not (0.0 <= hit_rate <= 1.0):
        raise ValueError("Invalid batch parameters")
    uncached_usd = (total_input_tokens / 1_000_000.0) * base_input_usd_per_m
    effective_mult = hit_rate * read_mult + (1.0 - hit_rate) * 1.0
    cached_usd = uncached_usd * effective_mult
    return {
        "total_input_tokens": total_input_tokens,
        "hit_rate": hit_rate,
        "uncached_usd": round(uncached_usd, 2),
        "cached_usd": round(cached_usd, 2),
        "savings_usd": round(uncached_usd - cached_usd, 2),
    }


def _unwrap_tool_def(tool: Any) -> dict[str, Any] | None:
    if not isinstance(tool, dict):
        return None
    if isinstance(tool.get("function"), dict):
        return tool["function"]
    return tool


def _iter_tool_entries(tools: Any) -> list[Any]:
    if not isinstance(tools, list):
        return []
    expanded: list[Any] = []
    for item in tools:
        if isinstance(item, dict):
            decls = item.get("functionDeclarations")
            if not isinstance(decls, list):
                decls = item.get("function_declarations")
            if isinstance(decls, list):
                expanded.extend(decls)
                continue
        expanded.append(item)
    return expanded


def _flatten_content_blocks(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if isinstance(item.get("text"), str):
                    parts.append(item["text"])
                elif isinstance(item.get("content"), str):
                    parts.append(item["content"])
                else:
                    parts.append(json.dumps(item, sort_keys=True, ensure_ascii=False))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    if isinstance(value, dict):
        if isinstance(value.get("parts"), list):
            return _flatten_content_blocks(value["parts"])
        if isinstance(value.get("text"), str):
            return value["text"]
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return str(value)


def _extract_system_text(rec: dict[str, Any]) -> str:
    attrs = rec.get("attributes") if isinstance(rec.get("attributes"), dict) else {}
    if "system" in rec and rec["system"] is not None:
        return _flatten_content_blocks(rec["system"])
    for key in ("systemInstruction", "system_instruction"):
        if key in rec and rec[key] is not None:
            return _flatten_content_blocks(rec[key])
    for akey in ("system", "systemInstruction", "gen_ai.system.instructions"):
        if akey in attrs and attrs[akey] is not None:
            return _flatten_content_blocks(attrs[akey])
    for list_key in ("messages", "input"):
        seq = rec.get(list_key)
        if isinstance(seq, list):
            sys_parts: list[str] = []
            for msg in seq:
                if not isinstance(msg, dict):
                    break
                role = str(msg.get("role", "")).strip().lower()
                if role in ("system", "developer"):
                    sys_parts.append(_flatten_content_blocks(msg.get("content", "")))
                else:
                    break
            if sys_parts:
                return "\n".join(sys_parts)
    return ""


def _extract_thinking_level(rec: dict[str, Any]) -> Any:
    attrs = rec.get("attributes") if isinstance(rec.get("attributes"), dict) else {}
    for key in ("thinking_level", "effort", "reasoning_effort"):
        if rec.get(key) is not None:
            return rec.get(key)
        if attrs.get(key) is not None:
            return attrs.get(key)
    output_cfg = rec.get("output_config")
    if isinstance(output_cfg, dict) and output_cfg.get("effort") is not None:
        return output_cfg.get("effort")
    reasoning_cfg = rec.get("reasoning")
    if isinstance(reasoning_cfg, dict) and reasoning_cfg.get("effort") is not None:
        return reasoning_cfg.get("effort")
    for gc_key in ("generationConfig", "generation_config"):
        gen_cfg = rec.get(gc_key)
        if isinstance(gen_cfg, dict):
            for tc_key in ("thinkingConfig", "thinking_config"):
                t_cfg = gen_cfg.get(tc_key)
                if isinstance(t_cfg, dict):
                    for lv_key in ("thinkingLevel", "thinking_level", "thinkingBudget", "thinking_budget"):
                        if t_cfg.get(lv_key) is not None:
                            return t_cfg.get(lv_key)
    return None


def _infer_provider(rec: dict[str, Any], model_name: str) -> str:
    attrs = rec.get("attributes") if isinstance(rec.get("attributes"), dict) else {}
    raw_prov = rec.get("provider") or attrs.get("gen_ai.system")
    if raw_prov is not None:
        norm = str(raw_prov).strip().lower()
        if norm in ("google", "gemini", "vertex_gemini"):
            return "google"
        if norm in ("openai", "azure_openai"):
            return "openai"
        if norm in ("anthropic", "claude", "vertex_claude", "bedrock_claude"):
            return "anthropic"
        return norm
    if "gemini" in model_name:
        return "google"
    if any(tok in model_name for tok in ("gpt-", "o1", "o3", "o4", "codex")):
        return "openai"
    return "anthropic"


def _is_link_or_junction(p: Path) -> bool:
    try:
        is_junc = getattr(os.path, "isjunction", None)
        return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)()) or bool(is_junc and is_junc(p))
    except OSError:
        return False


def _has_symlink_component(p: Path) -> bool:
    cur = p
    for _ in range(20):
        if _is_link_or_junction(cur):
            return True
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    return False


def _extract_usage_cache_telemetry(rec: dict[str, Any]) -> tuple[int, int, int] | None:
    usage = rec.get("usage") if isinstance(rec.get("usage"), dict) else None
    has_ab_keys = "cache_read_tokens" in rec or "cache_write_tokens" in rec or "cached_input_tokens" in rec
    if usage is None and not has_ab_keys:
        return None
    u = usage or {}
    raw_in = int(
        rec.get(
            "input_tokens",
            u.get("input_tokens", u.get("prompt_tokens", u.get("promptTokenCount", u.get("prompt_token_count", 0)))),
        )
        or 0
    )
    cw = int(
        rec.get("cache_write_tokens", u.get("cache_write_tokens", u.get("cache_creation_input_tokens", 0))) or 0
    )
    pt_details = u.get("prompt_tokens_details") if isinstance(u.get("prompt_tokens_details"), dict) else {}
    in_details = u.get("input_tokens_details") if isinstance(u.get("input_tokens_details"), dict) else {}
    nested_cr = pt_details.get("cached_tokens", in_details.get("cached_tokens", 0))
    cr = int(
        rec.get(
            "cache_read_tokens",
            rec.get(
                "cached_input_tokens",
                u.get(
                    "cache_read_tokens",
                    u.get(
                        "cached_input_tokens",
                        u.get(
                            "cache_read_input_tokens",
                            u.get(
                                "cached_tokens",
                                u.get("cachedContentTokenCount", u.get("cached_content_token_count", nested_cr)),
                            ),
                        ),
                    ),
                ),
            ),
        )
        or 0
    )
    if (
        "prompt_tokens" in u
        or "promptTokenCount" in u
        or "prompt_token_count" in u
        or "cached_input_tokens" in u
        or "cached_input_tokens" in rec
        or "input_tokens_details" in u
    ):
        eff_in = max(raw_in, cw + cr)
    elif "verified_pass" in rec:
        eff_in = max(raw_in, cw + cr)
    else:
        eff_in = raw_in + cw + cr
    return eff_in, cw, cr


def _extract_tool_names(tools: Any) -> list[str]:
    entries = _iter_tool_entries(tools)
    if not entries:
        return []
    names: list[str] = []
    for idx, tool in enumerate(entries):
        unwrapped = _unwrap_tool_def(tool)
        if unwrapped is not None:
            names.append(str(unwrapped.get("name", f"tool_{idx}")))
        else:
            names.append(str(tool))
    return names


def _extract_mcp_schema_key_orders(tools: Any) -> dict[str, list[str]]:
    entries = _iter_tool_entries(tools)
    if not entries:
        return {}
    orders: dict[str, list[str]] = {}
    for idx, tool in enumerate(entries):
        unwrapped = _unwrap_tool_def(tool)
        if unwrapped is None:
            continue
        name = str(unwrapped.get("name", f"tool_{idx}"))
        schema = unwrapped.get("inputSchema") or unwrapped.get("input_schema") or unwrapped.get("parameters")
        if isinstance(schema, dict) and isinstance(schema.get("properties"), dict):
            orders[name] = list(schema["properties"].keys())
    return orders


def _extract_tool_fingerprints(tools: Any) -> dict[str, str]:
    entries = _iter_tool_entries(tools)
    if not entries:
        return {}
    fps: dict[str, str] = {}
    for idx, tool in enumerate(entries):
        unwrapped = _unwrap_tool_def(tool)
        if unwrapped is None:
            continue
        name = str(unwrapped.get("name", f"tool_{idx}"))
        canonical = json.dumps(unwrapped, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        fps[name] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return fps


def _has_dynamic_timestamp(text: str) -> bool:
    return any(p.search(text) is not None for p in TIMESTAMP_PATTERNS)


def _normalize_trace_format(
    records: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """Normalize Claude stream-json, Claude project JSONL, Codex exec --json, and flat step traces."""
    has_subagent = any(bool(r.get("subagent")) for r in records if isinstance(r, dict))

    # 1. Codex CLI `exec --json` event stream (`thread.started` / `item.completed` / `turn.completed`)
    if any(isinstance(r, dict) and r.get("type") in ("thread.started", "turn.completed") for r in records):
        session_model = "gpt-6.2-sol"
        norm_turns: list[dict[str, Any]] = []
        for r in records:
            if not isinstance(r, dict):
                continue
            if r.get("type") == "thread.started" and r.get("model"):
                session_model = str(r["model"])
            elif r.get("type") == "turn.completed":
                norm_turns.append({
                    "turn": len(norm_turns) + 1,
                    "provider": "openai",
                    "model": str(r.get("model") or session_model),
                    "usage": r.get("usage") if isinstance(r.get("usage"), dict) else {},
                })
        return "codex_exec_json", (norm_turns or records), {"has_subagent": has_subagent}

    # 2. Modern Claude Code project session JSONL (`type: "assistant"` with nested `message.usage`)
    if any(
        isinstance(r, dict)
        and r.get("type") == "assistant"
        and isinstance(r.get("message"), dict)
        for r in records
    ):
        cc_turns: list[dict[str, Any]] = []
        for r in records:
            if not isinstance(r, dict) or r.get("type") != "assistant":
                continue
            msg = r.get("message") if isinstance(r.get("message"), dict) else {}
            entry: dict[str, Any] = {
                "turn": len(cc_turns) + 1,
                "provider": "anthropic",
                "model": str(msg.get("model") or r.get("model") or "claude-sonnet-5-5"),
            }
            if isinstance(msg.get("usage"), dict):
                entry["usage"] = msg["usage"]
            elif isinstance(r.get("usage"), dict):
                entry["usage"] = r["usage"]
            if "tools" in r:
                entry["tools"] = r["tools"]
            cc_turns.append(entry)
        return "claude_project_session", (cc_turns or records), {"has_subagent": has_subagent}

    # 3. Claude Code `--output-format stream-json` transcript (`type: "init"` + assistant/user turns + `type: "result"`)
    has_cc_init = any(
        isinstance(r, dict)
        and r.get("type") == "init"
        and ("claude_code_version" in r or "permissionMode" in r or isinstance(r.get("tools"), list))
        for r in records
    )
    has_cc_result = any(
        isinstance(r, dict) and r.get("type") == "result" and ("num_turns" in r or "modelUsage" in r)
        for r in records
    )
    if has_cc_init or has_cc_result:
        init_recs = [r for r in records if isinstance(r, dict) and r.get("type") == "init"]
        res_recs = [r for r in records if isinstance(r, dict) and r.get("type") == "result"]
        asst_recs = [r for r in records if isinstance(r, dict) and r.get("role") == "assistant"]
        session_model = str((init_recs[0].get("model") if init_recs else "") or "claude-sonnet-5-5")
        base_tools = init_recs[0].get("tools", []) if init_recs else []
        stream_turns: list[dict[str, Any]] = []
        # Preserve all init records so mid-session re-init with mutated tool order is still caught
        for idx_i, ir in enumerate(init_recs, start=1):
            stream_turns.append({
                "turn": idx_i,
                "provider": "anthropic",
                "model": str(ir.get("model") or session_model),
                "tools": ir.get("tools", []),
            })
        # Include any assistant records that carry per-turn usage
        for ar in asst_recs:
            if isinstance(ar.get("usage"), dict):
                stream_turns.append({
                    "turn": len(stream_turns) + 1,
                    "provider": "anthropic",
                    "model": str(ar.get("model") or session_model),
                    "tools": base_tools,
                    "usage": ar["usage"],
                })
        meta: dict[str, Any] = {
            "has_subagent": has_subagent,
            "aggregate_result": res_recs[-1] if res_recs else None,
            "assistant_turn_count": len(asst_recs),
            "session_model": session_model,
        }
        if not stream_turns and res_recs:
            stream_turns.append({
                "turn": 1,
                "provider": "anthropic",
                "model": session_model,
                "tools": base_tools,
            })
        return "claude_stream_json", stream_turns, meta

    # 4. Flat step telemetry JSONL (e.g., SWE-bench public step traces: step + tool_name + input_tokens, no request headers)
    if all(
        isinstance(r, dict)
        and ("step" in r or "tool_name" in r or "action_hash" in r)
        and "usage" not in r
        and "system" not in r
        and "systemInstruction" not in r
        and "tools" not in r
        and "messages" not in r
        and "cache_read_tokens" not in r
        for r in records
    ):
        return "flat_step_telemetry", records, {"has_subagent": has_subagent}

    return "api_request_trace", records, {"has_subagent": has_subagent}


def audit_trace_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Static prefix-invalidation audit across an ordered list of multi-turn request dicts."""
    if not records:
        raise ValueError("Trace contains zero turns")

    for idx_raw, rec_raw in enumerate(records, start=1):
        if not isinstance(rec_raw, dict):
            raise ValueError(f"Turn {idx_raw} is not a JSON object")

    trace_format, norm_records, fmt_meta = _normalize_trace_format(records)
    if trace_format == "flat_step_telemetry":
        tot_step_in = sum(int(r.get("input_tokens") or 0) for r in norm_records)
        return {
            "trace_format": trace_format,
            "turns_audited": len(norm_records),
            "status": "PASS",
            "high_findings": 0,
            "medium_findings": 0,
            "finding_codes": [],
            "findings": [],
            "telemetry_summary": {
                "total_effective_input_tokens": tot_step_in,
                "total_cache_write_tokens": 0,
                "total_cache_read_tokens": 0,
                "cache_hit_rate": None,
                "has_subagent_turns": bool(fmt_meta.get("has_subagent")),
            },
        }

    findings: list[AuditFinding] = []
    baseline_system: str | None = None
    baseline_tools: list[str] | None = None
    baseline_schema_keys: dict[str, list[str]] = {}
    baseline_tool_fps: dict[str, str] = {}
    warned_unsorted_tools: set[str] = set()
    warned_responses_instructions = False
    baseline_thinking: str | None = None
    prev_eligible_turn_seen = False
    post_warmup_zero_read_streak = 0
    total_eff_in = 0
    total_cw = 0
    total_cr = 0
    has_telemetry = False

    for idx, rec in enumerate(norm_records, start=1):
        if not isinstance(rec, dict):
            raise ValueError(f"Turn {idx} is not a JSON object")

        attrs = rec.get("attributes") if isinstance(rec.get("attributes"), dict) else {}
        turn_num = int(rec.get("turn", rec.get("run_index", idx)))
        model_name = str(rec.get("model") or attrs.get("gen_ai.request.model") or "").strip().lower()
        provider = _infer_provider(rec, model_name)
        system_text = _extract_system_text(rec)
        tools = rec.get("tools") if "tools" in rec else attrs.get("tools", [])
        prefix_tokens = rec.get("prefix_tokens")
        thinking_level = _extract_thinking_level(rec)

        # 1. Dynamic timestamp inside static system prefix
        if system_text and _has_dynamic_timestamp(system_text):
            findings.append(
                AuditFinding(
                    code="DYNAMIC_TIMESTAMP_IN_PREFIX",
                    severity="HIGH",
                    turn=turn_num,
                    message="Static system prompt contains timestamp/clock token that breaks byte-exact prefix reuse.",
                )
            )

        # 2. System prompt mutated mid-session
        if baseline_system is None:
            baseline_system = system_text
        elif system_text != baseline_system:
            findings.append(
                AuditFinding(
                    code="SYSTEM_PROMPT_MUTATED",
                    severity="HIGH",
                    turn=turn_num,
                    message="System prompt changed mid-session, invalidating system and downstream message cache.",
                )
            )

        # 3. Tool definition order jitter / addition / removal
        tool_names = _extract_tool_names(tools)
        if baseline_tools is None:
            baseline_tools = tool_names
        elif tool_names != baseline_tools:
            findings.append(
                AuditFinding(
                    code="TOOL_ORDER_JITTER",
                    severity="HIGH",
                    turn=turn_num,
                    message=(
                        f"Tool list changed/reordered mid-session (baseline={baseline_tools}, "
                        f"turn={tool_names}); invalidates tools -> system -> messages."
                    ),
                )
            )

        # 4. MCP/tool schema property key order jitter (HIGH) vs static unsorted keys (deduped MEDIUM)
        schema_keys = _extract_mcp_schema_key_orders(tools)
        for tool_name, keys in schema_keys.items():
            if tool_name in baseline_schema_keys and keys != baseline_schema_keys[tool_name]:
                findings.append(
                    AuditFinding(
                        code="MCP_SCHEMA_KEY_JITTER",
                        severity="HIGH",
                        turn=turn_num,
                        message=(
                            f"Tool '{tool_name}' schema property order mutated between turns "
                            f"({baseline_schema_keys[tool_name]} -> {keys}); breaks byte-exact prefix cache."
                        ),
                    )
                )
            elif len(keys) > 1 and keys != sorted(keys) and tool_name not in warned_unsorted_tools:
                warned_unsorted_tools.add(tool_name)
                findings.append(
                    AuditFinding(
                        code="UNSORTED_MCP_SCHEMA_KEYS",
                        severity="MEDIUM",
                        turn=turn_num,
                        message=(
                            f"Tool '{tool_name}' schema properties {keys} are not canonically sorted; "
                            "non-deterministic JSON key order risks silent cache misses."
                        ),
                    )
                )
        if idx == 1:
            baseline_schema_keys = schema_keys

        # 4b. Mid-session tool description/schema content mutation with identical tool names
        tool_fps = _extract_tool_fingerprints(tools)
        if idx == 1:
            baseline_tool_fps = tool_fps
        elif tool_names == baseline_tools:
            mutated_tools = [
                t_name for t_name, fp in tool_fps.items()
                if t_name in baseline_tool_fps and fp != baseline_tool_fps[t_name]
            ]
            if mutated_tools:
                findings.append(
                    AuditFinding(
                        code="TOOL_DEFINITION_MUTATED",
                        severity="HIGH",
                        turn=turn_num,
                        message=(
                            f"Tool definition content (description/schema) mutated mid-session for "
                            f"{mutated_tools}; invalidates tools -> system -> messages cache."
                        ),
                    )
                )

        # 5. Prefix below provider minimum token threshold
        if prefix_tokens is not None:
            min_tok = PROVIDER_MIN_PREFIX_TOKENS.get(provider, 1024)
            if int(prefix_tokens) < min_tok:
                findings.append(
                    AuditFinding(
                        code="PREFIX_BELOW_MIN_THRESHOLD",
                        severity="MEDIUM",
                        turn=turn_num,
                        message=(
                            f"Prefix ({prefix_tokens} tokens) is below {provider} minimum "
                            f"({min_tok} tokens); silently uncached with zero API error."
                        ),
                    )
                )

        # 6. Mid-session thinking_level / output_config.effort / reasoning.effort mutation
        if thinking_level is not None:
            norm_level = str(thinking_level).strip().lower()
            if baseline_thinking is None:
                baseline_thinking = norm_level
            elif norm_level != baseline_thinking:
                findings.append(
                    AuditFinding(
                        code="THINKING_LEVEL_CHANGED",
                        severity="MEDIUM",
                        turn=turn_num,
                        message=(
                            f"Reasoning/thinking level changed from '{baseline_thinking}' to '{norm_level}'; "
                            "invalidates full Gemini 4 cache or Claude message cache."
                        ),
                    )
                )

        # 7. OpenAI Responses API top-level instructions sits after cacheable prefix on GPT-6.2+
        if (
            not warned_responses_instructions
            and provider == "openai"
            and bool(rec.get("instructions"))
            and ("input" in rec or "6.2" in model_name)
        ):
            warned_responses_instructions = True
            findings.append(
                AuditFinding(
                    code="RESPONSES_INSTRUCTIONS_UNCACHED",
                    severity="MEDIUM",
                    turn=turn_num,
                    message=(
                        "OpenAI Responses API top-level 'instructions' sits after the cacheable prefix on GPT-6.2+; "
                        "place static instructions in the first 'developer' message of 'input' (not both) and verify cached_tokens."
                    ),
                )
            )

        # 8. Usage-telemetry verification: below-threshold input vs observed zero cache read on multi-turn traces
        telemetry = _extract_usage_cache_telemetry(rec)
        if telemetry is not None:
            has_telemetry = True
            eff_in, cw_tok, cr_tok = telemetry
            total_eff_in += eff_in
            total_cw += cw_tok
            total_cr += cr_tok
            min_tok = PROVIDER_MIN_PREFIX_TOKENS.get(provider, 1024)
            if prefix_tokens is None and 0 < eff_in < min_tok and cw_tok == 0 and cr_tok == 0:
                findings.append(
                    AuditFinding(
                        code="PREFIX_BELOW_MIN_THRESHOLD",
                        severity="MEDIUM",
                        turn=turn_num,
                        message=(
                            f"Observed input ({eff_in} tokens) is below {provider} minimum "
                            f"({min_tok} tokens); silently uncached with zero API error."
                        ),
                    )
                )
            if eff_in >= min_tok or cw_tok > 0 or cr_tok > 0:
                if prev_eligible_turn_seen:
                    if cr_tok == 0 and eff_in >= min_tok:
                        post_warmup_zero_read_streak += 1
                        if cw_tok > 0 or post_warmup_zero_read_streak >= 2:
                            findings.append(
                                AuditFinding(
                                    code="OBSERVED_ZERO_CACHE_READ",
                                    severity="HIGH",
                                    turn=turn_num,
                                    message=(
                                        f"Observed 0 cache_read tokens on eligible post-warmup turn "
                                        f"(input={eff_in}, cache_write={cw_tok}, streak={post_warmup_zero_read_streak}); "
                                        "verify hidden prefix mutation, TTL expiry, or server cache bypass."
                                    ),
                                )
                            )
                    elif cr_tok > 0:
                        post_warmup_zero_read_streak = 0
                prev_eligible_turn_seen = True

    # Aggregate session-result telemetry for Claude Code `stream-json` when per-turn usage wasn't emitted
    agg_res = fmt_meta.get("aggregate_result")
    reported_turns = len(norm_records)
    if trace_format == "claude_stream_json" and isinstance(agg_res, dict):
        num_t = int(agg_res.get("num_turns") or fmt_meta.get("assistant_turn_count") or len(norm_records))
        reported_turns = max(reported_turns, num_t)
        if not has_telemetry:
            agg_tel = _extract_usage_cache_telemetry(agg_res)
            if agg_tel is not None:
                has_telemetry = True
                total_eff_in, total_cw, total_cr = agg_tel
                min_tok = PROVIDER_MIN_PREFIX_TOKENS["anthropic"]
                if num_t >= 2 and total_eff_in >= min_tok * 2 and total_cr == 0:
                    findings.append(
                        AuditFinding(
                            code="OBSERVED_ZERO_CACHE_READ",
                            severity="HIGH",
                            turn=num_t,
                            message=(
                                f"Multi-turn Claude stream-json session ({num_t} turns, input={total_eff_in}) "
                                "recorded 0 cache_read_input_tokens."
                            ),
                        )
                    )

    high_count = sum(1 for f in findings if f.severity == "HIGH")
    medium_count = sum(1 for f in findings if f.severity == "MEDIUM")
    out_dict: dict[str, Any] = {
        "trace_format": trace_format,
        "turns_audited": reported_turns,
        "status": "PASS" if not findings else ("FAIL" if high_count > 0 else "WARN"),
        "high_findings": high_count,
        "medium_findings": medium_count,
        "finding_codes": sorted({f.code for f in findings}),
        "findings": [asdict(f) for f in findings],
    }
    if has_telemetry:
        out_dict["telemetry_summary"] = {
            "total_effective_input_tokens": total_eff_in,
            "total_cache_write_tokens": total_cw,
            "total_cache_read_tokens": total_cr,
            "cache_hit_rate": round(total_cr / total_eff_in, 4) if total_eff_in > 0 else None,
            "has_subagent_turns": bool(fmt_meta.get("has_subagent")),
        }
    return out_dict


def _filter_otel_containers(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(records) <= 1:
        return records
    parent_ids = {
        str(r.get("parent_span_id") or r.get("parentSpanId") or r.get("parent_id"))
        for r in records
        if (r.get("parent_span_id") or r.get("parentSpanId") or r.get("parent_id"))
    }
    if not parent_ids:
        return records
    filtered: list[dict[str, Any]] = []
    for r in records:
        sid = str(r.get("span_id") or r.get("spanId") or "")
        attrs = r.get("attributes") if isinstance(r.get("attributes"), dict) else {}
        op = str(attrs.get("gen_ai.operation.name") or r.get("gen_ai.operation.name") or "").lower()
        is_container = (
            sid in parent_ids
            and (r.get("kind") == "session" or op == "invoke_agent" or r.get("name") in ("agent.run", "session"))
            and "usage" not in r
            and "system" not in r
            and "systemInstruction" not in r
            and "tools" not in r
        )
        if not is_container:
            filtered.append(r)
    return filtered or records


def load_jsonl_trace(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Trace file not found: {path}")
    raw_text = path.read_text(encoding="utf-8-sig")
    stripped_doc = raw_text.strip()
    if not stripped_doc:
        raise ValueError("Trace file is empty")

    if stripped_doc.startswith("{") or stripped_doc.startswith("["):
        try:
            doc = json.loads(stripped_doc)
        except json.JSONDecodeError:
            doc = None
        if doc is not None:
            if isinstance(doc, list):
                if not doc:
                    raise ValueError("Trace file is empty")
                if not all(isinstance(x, dict) for x in doc):
                    raise ValueError("JSON trace array must contain only objects")
                return _filter_otel_containers(list(doc))
            if isinstance(doc, dict):
                if isinstance(doc.get("spans"), list):
                    recs = [s for s in doc["spans"] if isinstance(s, dict)]
                    if not recs:
                        raise ValueError("Trace file is empty")
                    return _filter_otel_containers(recs)
                if isinstance(doc.get("minimal_spans"), list):
                    recs = [s for s in doc["minimal_spans"] if isinstance(s, dict)]
                    if not recs:
                        raise ValueError("Trace file is empty")
                    return _filter_otel_containers(recs)
                if isinstance(doc.get("resourceSpans"), list):
                    recs = []
                    for rs in doc["resourceSpans"]:
                        if isinstance(rs, dict):
                            for ss in rs.get("scopeSpans", []):
                                if isinstance(ss, dict):
                                    for sp in ss.get("spans", []):
                                        if isinstance(sp, dict):
                                            recs.append(sp)
                    if not recs:
                        raise ValueError("Trace file is empty")
                    return _filter_otel_containers(recs)
                return [doc]
            raise ValueError("Trace root must be a JSON object or array")

    records: list[dict[str, Any]] = []
    for line_no, raw in enumerate(raw_text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON on line {line_no}: {exc.msg}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"Line {line_no} must be a JSON object")
        records.append(obj)
    if not records:
        raise ValueError("Trace file is empty")
    return _filter_otel_containers(records)


def build_cost_matrix() -> dict[str, Any]:
    """Generate cross-provider 2/10/50-turn cost matrix, breakeven turns, and sensitivity table."""
    hit_rates = [0.4521, 0.7606, 0.8041, 1.0]
    turn_horizons = [2, 10, 50]
    profiles_out: list[dict[str, Any]] = []

    for prof in PROVIDER_PROFILES:
        by_hit: dict[str, Any] = {}
        for h in hit_rates:
            h_key = f"{h * 100:.2f}%"
            by_hit[h_key] = {
                "breakeven_turns": compute_breakeven_turns(prof.write_mult, prof.read_mult, h),
                "horizons": {
                    str(k): compute_prefix_multiplier(k, prof.write_mult, prof.read_mult, h)
                    for k in turn_horizons
                },
            }
        profiles_out.append(
            {
                "key": prof.key,
                "label": prof.label,
                "provider": prof.provider,
                "write_mult": prof.write_mult,
                "read_mult": prof.read_mult,
                "min_prefix_tokens": prof.min_prefix_tokens,
                "ttl_note": prof.ttl_note,
                "base_input_usd_per_m": prof.base_input_usd_per_m,
                "sensitivity": by_hit,
            }
        )

    worked_examples = {
        "straitly_50_turn_sonnet55_5m_ideal": compute_session_cost(
            prefix_tokens=20_000,
            new_tokens_per_turn=1_000,
            turns=50,
            base_input_usd_per_m=2.00,
            write_mult=1.25,
            read_mult=0.05,
            hit_rate=1.0,
        ),
        "straitly_50_turn_sonnet55_5m_broken_prefix": compute_session_cost(
            prefix_tokens=20_000,
            new_tokens_per_turn=1_000,
            turns=50,
            base_input_usd_per_m=2.00,
            write_mult=1.25,
            read_mult=0.05,
            hit_rate=0.0,
            rewrite_every_turn=True,
        ),
        "requesty_40m_hydrogen_45_21pct": compute_aggregate_batch_cost(
            total_input_tokens=40_000_000,
            base_input_usd_per_m=1.50,
            read_mult=0.05,
            hit_rate=0.4521,
        ),
        "requesty_40m_hydrogen_80_41pct": compute_aggregate_batch_cost(
            total_input_tokens=40_000_000,
            base_input_usd_per_m=1.50,
            read_mult=0.05,
            hit_rate=0.8041,
        ),
        "gemini4_40k_max_cacheable_share": compute_gemini_max_cacheable_share(40_000),
    }

    return {
        "note": "Offline arithmetic grounded in 2026-11/12 public docs (Straitly/Requesty/TrueFoundry). Live cloud billing receipts are UNVERIFIED.",
        "reference_hit_rates_nov_2026_requesty": {
            "vertex_claude": 0.8760,
            "bedrock": 0.8715,
            "anthropic": 0.8041,
            "openai": 0.7606,
            "vertex_gemini": 0.4521,
        },
        "profiles": profiles_out,
        "worked_examples": worked_examples,
    }


def run_selftests() -> dict[str, Any]:
    """Run 18 deterministic unit/boundary/error self-tests."""
    results: list[dict[str, Any]] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        results.append({"name": name, "passed": bool(condition), "detail": detail})

    clean_tools = [
        {"name": "grep_search", "inputSchema": {"type": "object", "properties": {"path": {}, "query": {}}}},
        {"name": "read_file", "inputSchema": {"type": "object", "properties": {"end": {}, "path": {}, "start": {}}}},
    ]

    # 1. Clean stable multi-turn trace passes
    t1 = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "You are a coding assistant.", "tools": clean_tools, "prefix_tokens": 4096, "thinking_level": "medium"},
            {"turn": 2, "provider": "anthropic", "system": "You are a coding assistant.", "tools": clean_tools, "prefix_tokens": 4096, "thinking_level": "medium"},
            {"turn": 3, "provider": "anthropic", "system": "You are a coding assistant.", "tools": clean_tools, "prefix_tokens": 4096, "thinking_level": "medium"},
        ]
    )
    check("01_clean_stable_prefix_passes", t1["status"] == "PASS" and len(t1["findings"]) == 0, str(t1["status"]))

    # 2. Dynamic timestamp in static system prompt caught
    t2 = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "Static rules. Current time: 2026-12-12T08:00:01Z", "tools": clean_tools, "prefix_tokens": 2048},
            {"turn": 2, "provider": "anthropic", "system": "Static rules. Current time: 2026-12-12T08:00:45Z", "tools": clean_tools, "prefix_tokens": 2048},
        ]
    )
    check(
        "02_detects_dynamic_timestamp_in_prefix",
        "DYNAMIC_TIMESTAMP_IN_PREFIX" in t2["finding_codes"] and t2["status"] == "FAIL",
        str(t2["finding_codes"]),
    )

    # 3. Tool order jitter caught
    t3 = audit_trace_records(
        [
            {"turn": 1, "provider": "openai", "system": "Stable.", "tools": clean_tools, "prefix_tokens": 2048},
            {"turn": 2, "provider": "openai", "system": "Stable.", "tools": list(reversed(clean_tools)), "prefix_tokens": 2048},
        ]
    )
    check(
        "03_detects_tool_order_jitter",
        "TOOL_ORDER_JITTER" in t3["finding_codes"] and t3["status"] == "FAIL",
        str(t3["finding_codes"]),
    )

    # 4. Mid-session system prompt mutation caught
    t4 = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "Rule v1.", "tools": clean_tools, "prefix_tokens": 2048},
            {"turn": 2, "provider": "anthropic", "system": "Rule v1. Extra note.", "tools": clean_tools, "prefix_tokens": 2048},
        ]
    )
    check(
        "04_detects_system_prompt_mutated",
        "SYSTEM_PROMPT_MUTATED" in t4["finding_codes"] and t4["status"] == "FAIL",
        str(t4["finding_codes"]),
    )

    # 5. Unsorted MCP schema keys caught
    unsorted_tools = [
        {"name": "mcp_query", "inputSchema": {"type": "object", "properties": {"zeta": {}, "alpha": {}}}}
    ]
    t5 = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "Stable.", "tools": unsorted_tools, "prefix_tokens": 2048},
        ]
    )
    check(
        "05_detects_unsorted_mcp_schema_keys",
        "UNSORTED_MCP_SCHEMA_KEYS" in t5["finding_codes"] and t5["status"] == "WARN",
        str(t5["finding_codes"]),
    )

    # 6. Prefix below provider minimum threshold caught (Gemini 4096 & Anthropic 512)
    t6 = audit_trace_records(
        [
            {"turn": 1, "provider": "google", "system": "Stable.", "tools": clean_tools, "prefix_tokens": 2048},
            {"turn": 2, "provider": "anthropic", "system": "Stable.", "tools": clean_tools, "prefix_tokens": 300},
        ]
    )
    check(
        "06_detects_prefix_below_min_threshold",
        t6["finding_codes"] == ["PREFIX_BELOW_MIN_THRESHOLD"] and t6["medium_findings"] == 2,
        str(t6["finding_codes"]),
    )

    # 7. Thinking level mutation caught
    t7 = audit_trace_records(
        [
            {"turn": 1, "provider": "google", "system": "Stable.", "tools": clean_tools, "prefix_tokens": 8192, "thinking_level": "medium"},
            {"turn": 2, "provider": "google", "system": "Stable.", "tools": clean_tools, "prefix_tokens": 8192, "thinking_level": "high"},
        ]
    )
    check(
        "07_detects_thinking_level_changed",
        "THINKING_LEVEL_CHANGED" in t7["finding_codes"] and t7["status"] == "WARN",
        str(t7["finding_codes"]),
    )

    # 8. Exact 10-turn provider multipliers match Straitly table
    m_ds = compute_prefix_multiplier(10, 1.0, 0.02, 1.0)["cached_units"]
    m_gm = compute_prefix_multiplier(10, 1.0, 0.05, 1.0)["cached_units"]
    m_fb = compute_prefix_multiplier(10, 1.25, 0.025, 1.0)["cached_units"]
    m_sn = compute_prefix_multiplier(10, 1.25, 0.05, 1.0)["cached_units"]
    m_1h = compute_prefix_multiplier(10, 2.0, 0.05, 1.0)["cached_units"]
    check(
        "08_verifies_10_turn_provider_multipliers",
        (m_ds, m_gm, m_fb, m_sn, m_1h) == (1.18, 1.45, 1.475, 1.7, 2.45),
        f"{(m_ds, m_gm, m_fb, m_sn, m_1h)}",
    )

    # 9. Exact 50-turn Sonnet 5.5 coding agent worked example ($2.10 -> $0.248, broken -> $2.60)
    s50_ok = compute_session_cost(20_000, 1_000, 50, 2.0, 1.25, 0.05, 1.0)
    s50_bad = compute_session_cost(20_000, 1_000, 50, 2.0, 1.25, 0.05, 0.0, rewrite_every_turn=True)
    check(
        "09_verifies_50_turn_sonnet_worked_example",
        s50_ok["uncached_usd"] == 2.1 and s50_ok["cached_usd"] == 0.248 and s50_bad["cached_usd"] == 2.6,
        f"ok={s50_ok['cached_usd']}, bad={s50_bad['cached_usd']}",
    )

    # 10. Breakeven turns: 5m=2, 1h@100%=3, 1h@45.21%=4, 0% hit=None
    b_5m = compute_breakeven_turns(1.25, 0.05, 1.0)
    b_1h = compute_breakeven_turns(2.0, 0.05, 1.0)
    b_1h_low = compute_breakeven_turns(2.0, 0.05, 0.4521)
    b_zero = compute_breakeven_turns(1.25, 0.05, 0.0)
    check(
        "10_verifies_breakeven_turns_and_hit_rate",
        (b_5m, b_1h, b_1h_low, b_zero) == (2, 3, 4, None),
        f"{(b_5m, b_1h, b_1h_low, b_zero)}",
    )

    # 11. Requesty 40M Hydrogen example ($60 -> $34.23 at 45.21%) & 2,050-token window (94.875%)
    r40 = compute_aggregate_batch_cost(40_000_000, 1.50, 0.05, 0.4521)
    g_share = compute_gemini_max_cacheable_share(40_000)
    check(
        "11_verifies_requesty_40m_hydrogen_and_2050_window",
        r40["uncached_usd"] == 60.0 and r40["cached_usd"] == 34.23 and g_share == 0.94875,
        f"r40={r40['cached_usd']}, share={g_share}",
    )

    # 12. Missing, empty, and malformed JSONL raise expected errors cleanly
    err_ok = True
    try:
        load_jsonl_trace(Path("nonexistent_prompt_cache_trace_file.jsonl"))
        err_ok = False
    except FileNotFoundError:
        pass
    with tempfile.TemporaryDirectory() as tmpdir:
        bad_file = Path(tmpdir) / "bad.jsonl"
        bad_file.write_text("{not valid json\n", encoding="utf-8")
        try:
            load_jsonl_trace(bad_file)
            err_ok = False
        except ValueError:
            pass
        empty_file = Path(tmpdir) / "empty.jsonl"
        empty_file.write_text("\n   \n", encoding="utf-8")
        try:
            load_jsonl_trace(empty_file)
            err_ok = False
        except ValueError:
            pass
    check("12_handles_missing_empty_malformed_jsonl", err_ok, "FileNotFoundError/ValueError verified")

    # 13. OpenAI Chat nested function tools & messages[0] system prompt mutation caught
    oa_tools_a = [
        {"type": "function", "function": {"name": "read_file", "parameters": {"type": "object", "properties": {"path": {}}}}},
        {"type": "function", "function": {"name": "grep_search", "parameters": {"type": "object", "properties": {"query": {}}}}},
    ]
    t13 = audit_trace_records(
        [
            {"turn": 1, "provider": "openai", "messages": [{"role": "system", "content": "Rules v1."}], "tools": oa_tools_a, "prefix_tokens": 2048},
            {"turn": 2, "provider": "openai", "messages": [{"role": "system", "content": "Rules v1. Current time: 2026-12-12T10:00:05Z"}], "tools": list(reversed(oa_tools_a)), "prefix_tokens": 2048},
        ]
    )
    check(
        "13_detects_openai_nested_tools_and_messages0_system",
        t13["status"] == "FAIL"
        and "TOOL_ORDER_JITTER" in t13["finding_codes"]
        and "SYSTEM_PROMPT_MUTATED" in t13["finding_codes"]
        and "DYNAMIC_TIMESTAMP_IN_PREFIX" in t13["finding_codes"],
        str(t13["finding_codes"]),
    )

    # 14. Gemini systemInstruction mutation caught
    t14 = audit_trace_records(
        [
            {"turn": 1, "provider": "google", "systemInstruction": {"parts": [{"text": "Repo rules."}]}, "prefix_tokens": 8192},
            {"turn": 2, "provider": "google", "systemInstruction": {"parts": [{"text": "Repo rules. 2026-12-12T10:05:00Z"}]}, "prefix_tokens": 8192},
        ]
    )
    check(
        "14_detects_gemini_systemInstruction_mutation",
        t14["status"] == "FAIL"
        and "SYSTEM_PROMPT_MUTATED" in t14["finding_codes"]
        and "DYNAMIC_TIMESTAMP_IN_PREFIX" in t14["finding_codes"],
        str(t14["finding_codes"]),
    )

    # 15. Mid-session tool description/schema content mutation caught even when tool names & order match
    t15 = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "Stable.", "tools": [{"name": "read_file", "description": "Read (tabs=1)"}], "prefix_tokens": 4096},
            {"turn": 2, "provider": "anthropic", "system": "Stable.", "tools": [{"name": "read_file", "description": "Read (tabs=2)"}], "prefix_tokens": 4096},
        ]
    )
    check(
        "15_detects_tool_definition_content_mutation",
        t15["status"] == "FAIL" and "TOOL_DEFINITION_MUTATED" in t15["finding_codes"],
        str(t15["finding_codes"]),
    )

    # 16. Anthropic content-block system stability (dict key order) & nested output_config.effort change
    t16_ok = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": [{"type": "text", "text": "Stable.", "cache_control": {"type": "ephemeral"}}], "prefix_tokens": 4096},
            {"turn": 2, "provider": "anthropic", "system": [{"text": "Stable.", "type": "text", "cache_control": {"type": "ephemeral"}}], "prefix_tokens": 4096},
        ]
    )
    t16_eff = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "Stable.", "output_config": {"effort": "medium"}, "prefix_tokens": 4096},
            {"turn": 2, "provider": "anthropic", "system": "Stable.", "output_config": {"effort": "high"}, "prefix_tokens": 4096},
        ]
    )
    check(
        "16_anthropic_content_blocks_and_output_config_effort",
        t16_ok["status"] == "PASS" and "THINKING_LEVEL_CHANGED" in t16_eff["finding_codes"],
        f"ok={t16_ok['status']}, eff={t16_eff['finding_codes']}",
    )

    # 17. OpenAI Responses top-level instructions flagged & benign prose does not false-positive timestamp
    t17_resp = audit_trace_records(
        [
            {"turn": 1, "provider": "openai", "model": "gpt-6.2-sol", "instructions": "Static rules", "input": [{"role": "user", "content": "hi"}], "prefix_tokens": 9600},
        ]
    )
    t17_prose = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "Right now: run pytest. Ticket ref 1800555123.", "prefix_tokens": 4096},
        ]
    )
    check(
        "17_responses_instructions_and_benign_prose_boundary",
        "RESPONSES_INSTRUCTIONS_UNCACHED" in t17_resp["finding_codes"] and t17_prose["status"] == "PASS",
        f"resp={t17_resp['finding_codes']}, prose={t17_prose['status']}",
    )

    # 18. Unsorted MCP schema deduped across stable turns & cross-turn key jitter escalated to HIGH
    t18_stable = audit_trace_records(
        [
            {"turn": t, "provider": "anthropic", "system": "Stable.", "tools": unsorted_tools, "prefix_tokens": 2048}
            for t in range(1, 5)
        ]
    )
    jitter_tools = [
        {"name": "mcp_query", "inputSchema": {"type": "object", "properties": {"alpha": {}, "zeta": {}}}}
    ]
    t18_jitter = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "Stable.", "tools": unsorted_tools, "prefix_tokens": 2048},
            {"turn": 2, "provider": "anthropic", "system": "Stable.", "tools": jitter_tools, "prefix_tokens": 2048},
        ]
    )
    check(
        "18_mcp_schema_dedupe_and_cross_turn_jitter_high",
        len(t18_stable["findings"]) == 1
        and t18_jitter["status"] == "FAIL"
        and "MCP_SCHEMA_KEY_JITTER" in t18_jitter["finding_codes"],
        f"stable_n={len(t18_stable['findings'])}, jitter={t18_jitter['finding_codes']}",
    )

    # 19. UTF-8 BOM JSONL trace loads cleanly
    with tempfile.TemporaryDirectory() as tmp19:
        bom_f = Path(tmp19) / "bom.jsonl"
        bom_f.write_text(
            json.dumps({"turn": 1, "provider": "anthropic", "system": "Stable.", "prefix_tokens": 2048}) + "\n"
            + json.dumps({"turn": 2, "provider": "anthropic", "system": "Stable.", "prefix_tokens": 2048}) + "\n",
            encoding="utf-8-sig",
        )
        t19 = audit_trace_records(load_jsonl_trace(bom_f))
    check("19_utf8_bom_jsonl_supported", t19["status"] == "PASS" and t19["turns_audited"] == 2, str(t19["status"]))

    # 20. Gemini functionDeclarations tool order jitter caught accurately
    gem_t1 = [{"functionDeclarations": [{"name": "a_tool", "parameters": {"properties": {"k": {}}}}, {"name": "b_tool", "parameters": {"properties": {"k": {}}}}]}]
    gem_t2 = [{"functionDeclarations": list(reversed(gem_t1[0]["functionDeclarations"]))}]
    t20 = audit_trace_records(
        [
            {"turn": 1, "provider": "google", "systemInstruction": {"parts": [{"text": "Stable."}]}, "tools": gem_t1, "prefix_tokens": 8192},
            {"turn": 2, "provider": "google", "systemInstruction": {"parts": [{"text": "Stable."}]}, "tools": gem_t2, "prefix_tokens": 8192},
        ]
    )
    check("20_gemini_functionDeclarations_tool_order_jitter", t20["status"] == "FAIL" and "TOOL_ORDER_JITTER" in t20["finding_codes"], str(t20["finding_codes"]))

    # 21. Gemini functionDeclarations MCP schema key jitter & description mutation caught
    gem_m1 = [{"functionDeclarations": [{"name": "m", "description": "v1", "parameters": {"properties": {"a": {}, "z": {}}}}]}]
    gem_m2 = [{"functionDeclarations": [{"name": "m", "description": "v2", "parameters": {"properties": {"z": {}, "a": {}}}}]}]
    t21 = audit_trace_records(
        [
            {"turn": 1, "provider": "google", "systemInstruction": {"parts": [{"text": "S."}]}, "tools": gem_m1, "prefix_tokens": 8192},
            {"turn": 2, "provider": "google", "systemInstruction": {"parts": [{"text": "S."}]}, "tools": gem_m2, "prefix_tokens": 8192},
        ]
    )
    check(
        "21_gemini_functionDeclarations_schema_and_def_mutation",
        "MCP_SCHEMA_KEY_JITTER" in t21["finding_codes"] and "TOOL_DEFINITION_MUTATED" in t21["finding_codes"],
        str(t21["finding_codes"]),
    )

    # 22. Gemini generationConfig.thinkingConfig.thinkingLevel & OpenAI reasoning_effort changes caught
    t22_g = audit_trace_records(
        [
            {"turn": 1, "model": "gemini-4-pro", "generationConfig": {"thinkingConfig": {"thinkingLevel": "LOW"}}, "prefix_tokens": 8192},
            {"turn": 2, "model": "gemini-4-pro", "generationConfig": {"thinkingConfig": {"thinkingLevel": "HIGH"}}, "prefix_tokens": 8192},
        ]
    )
    t22_o = audit_trace_records(
        [
            {"turn": 1, "model": "gpt-6.2-sol", "reasoning_effort": "low", "prefix_tokens": 4096},
            {"turn": 2, "model": "gpt-6.2-sol", "reasoning_effort": "high", "prefix_tokens": 4096},
        ]
    )
    check(
        "22_gemini_thinkingConfig_and_openai_reasoning_effort",
        "THINKING_LEVEL_CHANGED" in t22_g["finding_codes"] and "THINKING_LEVEL_CHANGED" in t22_o["finding_codes"],
        f"g={t22_g['finding_codes']}, o={t22_o['finding_codes']}",
    )

    # 23. Usage telemetry: repeated cache_write with 0 cache_read triggers OBSERVED_ZERO_CACHE_READ
    t23 = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "system": "S.", "usage": {"input_tokens": 400, "cache_creation_input_tokens": 4096, "cache_read_input_tokens": 0}},
            {"turn": 2, "provider": "anthropic", "system": "S.", "usage": {"input_tokens": 500, "cache_creation_input_tokens": 4096, "cache_read_input_tokens": 0}},
        ]
    )
    check("23_observed_zero_cache_read_on_rewrite", t23["status"] == "FAIL" and "OBSERVED_ZERO_CACHE_READ" in t23["finding_codes"], str(t23["finding_codes"]))

    # 24. Usage telemetry: consecutive implicit cache misses (0 cachedContentTokenCount across 3 turns) caught
    t24 = audit_trace_records(
        [
            {"turn": i, "model": "gemini-4-pro", "usage": {"promptTokenCount": 8192, "cachedContentTokenCount": 0}}
            for i in (1, 2, 3)
        ]
    )
    check("24_observed_zero_cache_read_on_implicit_streak", t24["status"] == "FAIL" and "OBSERVED_ZERO_CACHE_READ" in t24["finding_codes"], str(t24["finding_codes"]))

    # 25. Usage telemetry: cold turn 1 -> warm turn 2 passes cleanly without false positive
    t25 = audit_trace_records(
        [
            {"turn": 1, "model": "gemini-4-pro", "usage": {"promptTokenCount": 8192, "cachedContentTokenCount": 0}},
            {"turn": 2, "model": "gemini-4-pro", "usage": {"promptTokenCount": 8600, "cachedContentTokenCount": 8000}},
        ]
    )
    check("25_warm_turn2_usage_passes", t25["status"] == "PASS", str(t25))

    # 26. Usage telemetry: short input below provider min threshold emits MEDIUM PREFIX_BELOW_MIN_THRESHOLD (no false HIGH)
    t26 = audit_trace_records(
        [
            {"turn": 1, "provider": "anthropic", "usage": {"input_tokens": 250, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}},
            {"turn": 2, "provider": "anthropic", "usage": {"input_tokens": 300, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}},
        ]
    )
    check("26_short_usage_emits_below_min_threshold_only", t26["status"] == "WARN" and t26["finding_codes"] == ["PREFIX_BELOW_MIN_THRESHOLD"], str(t26))

    # 27. OTel GenAI {spans:[...]} trace bundle loads and filters root session container
    with tempfile.TemporaryDirectory() as tmp27:
        otel_f = Path(tmp27) / "otel.json"
        otel_f.write_text(
            json.dumps(
                {
                    "spans": [
                        {"span_id": "root", "parent_span_id": None, "name": "agent.run", "kind": "session"},
                        {"span_id": "s1", "parent_span_id": "root", "attributes": {"gen_ai.request.model": "claude-sonnet-5.5"}, "usage": {"input_tokens": 400, "cache_creation_input_tokens": 5000, "cache_read_input_tokens": 0}},
                        {"span_id": "s2", "parent_span_id": "root", "attributes": {"gen_ai.request.model": "claude-sonnet-5.5"}, "usage": {"input_tokens": 500, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 5000}},
                    ]
                }
            ),
            encoding="utf-8",
        )
        t27 = audit_trace_records(load_jsonl_trace(otel_f))
    check("27_otel_spans_bundle_supported", t27["status"] == "PASS" and t27["turns_audited"] == 2, str(t27))

    # 28. docs/22 run_ab_eval.py exported arm JSONL audited accurately (warm PASS vs cold FAIL)
    t28_ok = audit_trace_records(
        [
            {"task_id": "a", "verified_pass": True, "input_tokens": 1000, "cache_write_tokens": 6000, "cache_read_tokens": 0},
            {"task_id": "b", "verified_pass": True, "input_tokens": 1100, "cache_write_tokens": 0, "cache_read_tokens": 6000},
        ]
    )
    t28_bad = audit_trace_records(
        [
            {"task_id": "a", "verified_pass": True, "input_tokens": 6000, "cache_write_tokens": 6000, "cache_read_tokens": 0},
            {"task_id": "b", "verified_pass": False, "input_tokens": 6200, "cache_write_tokens": 6200, "cache_read_tokens": 0},
        ]
    )
    check(
        "28_ab_eval_exported_arm_jsonl_supported",
        t28_ok["status"] == "PASS" and t28_bad["status"] == "FAIL" and "OBSERVED_ZERO_CACHE_READ" in t28_bad["finding_codes"],
        f"ok={t28_ok['status']}, bad={t28_bad['finding_codes']}",
    )

    # 29. Claude Code stream-json transcript passes without false TOOL_ORDER_JITTER and computes cache_hit_rate
    t29_ok = audit_trace_records([
        {"type": "init", "claude_code_version": "2.1.294", "model": "claude-haiku-5-5", "tools": ["Bash", "Edit", "Read"]},
        {"role": "assistant", "subagent": False, "content": [{"tool_use": "Read", "input": {"file_path": "a.py"}}]},
        {"role": "user", "subagent": False, "content": [{"tool_result": "x = 1"}]},
        {"type": "result", "is_error": False, "num_turns": 6, "usage": {"input_tokens": 20, "cache_creation_input_tokens": 10000, "cache_read_input_tokens": 90000}},
    ])
    t29_zero = audit_trace_records([
        {"type": "init", "claude_code_version": "2.1.294", "model": "claude-haiku-5-5", "tools": ["Bash", "Read"]},
        {"role": "assistant", "content": [{"tool_use": "Read", "input": {"file_path": "a.py"}}]},
        {"type": "result", "is_error": False, "num_turns": 5, "usage": {"input_tokens": 100, "cache_creation_input_tokens": 12000, "cache_read_input_tokens": 0}},
    ])
    check(
        "29_claude_stream_json_warm_pass_and_zero_read_fail",
        t29_ok["status"] == "PASS"
        and (t29_ok.get("telemetry_summary") or {}).get("cache_hit_rate", 0) > 0.89
        and t29_zero["status"] == "FAIL"
        and "OBSERVED_ZERO_CACHE_READ" in t29_zero["finding_codes"],
        f"ok={t29_ok['status']}, zero={t29_zero['finding_codes']}",
    )

    # 30. Modern Claude project session JSONL (type="assistant" with nested message.usage) supported
    t30 = audit_trace_records([
        {"type": "assistant", "message": {"model": "claude-sonnet-5-5", "usage": {"input_tokens": 80, "cache_creation_input_tokens": 4800, "cache_read_input_tokens": 0}}},
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}},
        {"type": "assistant", "message": {"model": "claude-sonnet-5-5", "usage": {"input_tokens": 60, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 4800}}},
    ])
    check(
        "30_modern_claude_project_session_jsonl_supported",
        t30["status"] == "PASS" and t30["trace_format"] == "claude_project_session" and t30["turns_audited"] == 2,
        str(t30),
    )

    # 31. Codex CLI exec --json warm vs post-warmup zero-cached-input streak
    t31_ok = audit_trace_records([
        {"type": "thread.started", "model": "gpt-6.2-sol"},
        {"type": "turn.completed", "usage": {"input_tokens": 5000, "cached_input_tokens": 0}},
        {"type": "turn.completed", "usage": {"input_tokens": 5500, "cached_input_tokens": 4800}},
    ])
    t31_bad = audit_trace_records([
        {"type": "thread.started", "model": "gpt-6.2-sol"},
        {"type": "turn.completed", "usage": {"input_tokens": 5000, "cached_input_tokens": 0}},
        {"type": "turn.completed", "usage": {"input_tokens": 5500, "cached_input_tokens": 0}},
        {"type": "turn.completed", "usage": {"input_tokens": 6000, "cached_input_tokens": 0}},
    ])
    check(
        "31_codex_exec_json_warm_pass_and_cold_streak_fail",
        t31_ok["status"] == "PASS" and t31_bad["status"] == "FAIL" and "OBSERVED_ZERO_CACHE_READ" in t31_bad["finding_codes"],
        f"ok={t31_ok['status']}, bad={t31_bad['finding_codes']}",
    )

    # 32. Flat step telemetry JSONL & symlink/junction PATH_ESCAPE check
    t32_flat = audit_trace_records([
        {"session_id": "s1", "step": 1, "tool_name": "bash", "input_tokens": 1900},
        {"session_id": "s1", "step": 2, "tool_name": "bash", "input_tokens": 2100},
    ])
    j32_ok = False
    with tempfile.TemporaryDirectory() as tmp32:
        p_real = Path(tmp32) / "real"
        p_real.mkdir()
        (p_real / "t.jsonl").write_text(json.dumps({"turn": 1, "provider": "anthropic", "system": "S.", "prefix_tokens": 2048}) + "\n", encoding="utf-8")
        p_link = Path(tmp32) / "link_dir"
        try:
            if os.name == "nt":
                import subprocess as _sp
                c32 = _sp.run(["cmd", "/c", "mklink", "/J", str(p_link), str(p_real)], capture_output=True).returncode == 0
            else:
                os.symlink(str(p_real), str(p_link), target_is_directory=True)
                c32 = True
            if c32:
                j32_ok = _has_symlink_component(p_link / "t.jsonl") and not _has_symlink_component(p_real / "t.jsonl")
        finally:
            if os.name == "nt" and p_link.exists():
                import subprocess as _sp
                _sp.run(["cmd", "/c", "rmdir", str(p_link)], capture_output=True)
            elif p_link.is_symlink():
                p_link.unlink(missing_ok=True)
    check(
        "32_flat_step_telemetry_and_junction_escape_guard",
        t32_flat["status"] == "PASS" and t32_flat["trace_format"] == "flat_step_telemetry" and j32_ok,
        f"flat={t32_flat['trace_format']}, junc={j32_ok}",
    )

    passed = sum(1 for r in results if r["passed"])
    return {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "all_passed": passed == len(results),
        "cases": results,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Audit multi-turn JSONL traces for prompt cache invalidation and compute cross-provider cache cost math."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic self-tests.")
    parser.add_argument("--run-matrix", action="store_true", help="Compute cross-provider cost & sensitivity matrix.")
    parser.add_argument("--audit-trace", type=Path, help="Path to multi-turn request/session JSONL trace to audit.")
    parser.add_argument("--warn-only", action="store_true", help="Exit 0 even when HIGH trace findings occur.")
    parser.add_argument("--json", action="store_true", help="Emit pure UTF-8 JSON report to stdout.")
    parser.add_argument("--json-out", type=Path, help="Optional path to write JSON report.")
    args = parser.parse_args(argv)

    if not (args.selftest or args.run_matrix or args.audit_trace):
        parser.print_usage(sys.stderr)
        print("Error: specify at least one of --selftest, --run-matrix, or --audit-trace.", file=sys.stderr)
        return 2

    output: dict[str, Any] = {}
    exit_code = 0

    if args.selftest:
        st = run_selftests()
        output["selftest"] = st
        if not st["all_passed"]:
            exit_code = 1

    if args.run_matrix:
        output["cost_matrix"] = build_cost_matrix()

    if args.audit_trace:
        if _has_symlink_component(args.audit_trace):
            err_payload = {"ok": False, "error_code": "PATH_ESCAPE", "error": "--audit-trace traverses symlink or NTFS junction."}
            if args.json:
                print(json.dumps(err_payload, ensure_ascii=False, indent=2))
            else:
                print(f"Audit error: {err_payload['error']}", file=sys.stderr)
            return 2
        try:
            records = load_jsonl_trace(args.audit_trace)
            audit_res = audit_trace_records(records)
        except (FileNotFoundError, ValueError) as exc:
            if args.json:
                print(json.dumps({"ok": False, "error_code": "INVALID_TRACE", "error": str(exc)}, ensure_ascii=False, indent=2))
            else:
                print(f"Audit error: {exc}", file=sys.stderr)
            return 1
        output["trace_audit"] = audit_res
        if audit_res["status"] == "FAIL" and not args.warn_only:
            exit_code = 1

    rendered = json.dumps(output, ensure_ascii=False, indent=2)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")

    if args.json:
        print(rendered)
        return exit_code

    # Compact stdout summary
    summary_lines: list[str] = []
    if "selftest" in output:
        st = output["selftest"]
        summary_lines.append(f"[selftest] {st['passed']}/{st['total']} passed (all_passed={st['all_passed']})")
    if "cost_matrix" in output:
        we = output["cost_matrix"]["worked_examples"]
        s50 = we["straitly_50_turn_sonnet55_5m_ideal"]
        s50b = we["straitly_50_turn_sonnet55_5m_broken_prefix"]
        r40 = we["requesty_40m_hydrogen_45_21pct"]
        summary_lines.append(
            f"[matrix] 50-turn Sonnet 5.5 5m: ${s50['uncached_usd']} -> ${s50['cached_usd']} "
            f"(-{s50['savings_pct']}%), broken prefix -> ${s50b['cached_usd']}; "
            f"40M Hydrogen @45.21%: ${r40['uncached_usd']} -> ${r40['cached_usd']}"
        )
    if "trace_audit" in output:
        ta = output["trace_audit"]
        summary_lines.append(
            f"[trace] status={ta['status']} turns={ta['turns_audited']} "
            f"high={ta['high_findings']} medium={ta['medium_findings']} codes={ta['finding_codes']}"
        )
    print("\n".join(summary_lines))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
