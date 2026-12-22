#!/usr/bin/env python3
"""Offline Coding-Agent Edit Format Reliability Benchmark (Pure Python 3 Stdlib).

Compares 4 coding-agent file edit interfaces deterministically without external
APIs or packages:
  1. unified_diff       - strict context + hunk diff application
  2. str_replace        - exact substring replacement (first-match vs strict-unique)
  3. line_number_patch  - bare 1-based line-range overwrite (no content anchor)
  4. hashline_anchor    - allocation-based 5-char line anchor + checksum + atomic batch

Scenarios verified:
  A. Clean single-site edit (baseline success & token overhead)
  B. Concurrent upstream line shift (stale context -> silent corruption vs E_STALE_ANCHOR)
  C. Repeated byte-identical boilerplate (ambiguous target -> silent corruption vs exact anchor)
  D. Whitespace / indentation drift in recalled context
  E. Multi-hunk edit (top-down line drift vs atomic disjoint batch & E_BATCH_OVERLAP)
  F. Token overhead tradeoff on short dense files (quantifying counterexample)

Exit codes:
  0 - All checks passed as expected
  1 - Selftest or benchmark assertion failed
  2 - Missing or invalid CLI arguments
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SAMPLE_SOURCE = """\
def load_config():
    return {"mode": "prod", "retries": 3}


def handle_alpha(req):
    if not req:
        return {"status": "ok"}
    return {"status": "alpha"}


def handle_beta(req):
    if not req:
        return {"status": "ok"}
    return {"status": "beta"}


def finalize_response(payload):
    payload["version"] = 1
    return payload
"""


def approx_tokens(text: str) -> int:
    """Deterministic ~4 chars/token estimator for offline overhead comparisons."""
    return max(1, math.ceil(len(text) / 4))


def _canon_line(line: str) -> str:
    return line.rstrip("\r\n").rstrip(" \t")


def line_checksum(line: str) -> str:
    """Canonicalized checksum (strips CR & trailing whitespace, like pi-hashline-edit-pro)."""
    return hashlib.sha256(_canon_line(line).encode("utf-8")).hexdigest()[:8]


def neighborhood_checksum(lines: List[str], idx: int) -> str:
    """Context-bound 8-hex checksum (line + +/-3 canonical neighbors + total lines) preventing blank-line shift collisions."""
    lo = max(0, idx - 3)
    hi = min(len(lines), idx + 4)
    win = "\n".join(f"{k - idx}:{_canon_line(lines[k])}" for k in range(lo, hi))
    payload = f"N={len(lines)}@{idx}\n{win}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]


@dataclass
class EditOutcome:
    ok: bool
    code: str
    content: str
    silent_corruption: bool = False
    fresh_anchors: Optional[List[str]] = None
    detail: str = ""


class HashlineSession:
    """Allocation-based 5-char lowercase anchor session (modeled on pi-hashline-edit-pro)."""

    ALPHABET = "abcdefghjkmnpqrstuvwxyz"  # unambiguous lowercase letters (base 23)
    BASE = len(ALPHABET)
    SPACE = BASE ** 5  # 6,436,343 unique 5-char anchors
    START_COUNTER = 100
    STRIDE = 7919  # prime coprime to 23**5
    INV_STRIDE = pow(STRIDE, -1, SPACE)

    def __init__(self) -> None:
        self._counter = self.START_COUNTER
        self._served: Dict[str, Tuple[int, str]] = {}  # anchor -> (0-based idx, checksum)
        self._line_to_anchor: List[str] = []

    @classmethod
    def mint_for_index(cls, idx: int) -> str:
        n = (cls.START_COUNTER + idx * cls.STRIDE) % cls.SPACE
        chars = []
        for _ in range(5):
            chars.append(cls.ALPHABET[n % cls.BASE])
            n //= cls.BASE
        return "".join(chars)

    @classmethod
    def decode_anchor_index(cls, anc: str) -> Optional[int]:
        if len(anc) != 5 or any(ch not in cls.ALPHABET for ch in anc):
            return None
        val = 0
        mult = 1
        for ch in anc:
            val += cls.ALPHABET.index(ch) * mult
            mult *= cls.BASE
        idx = ((val - cls.START_COUNTER) * cls.INV_STRIDE) % cls.SPACE
        if cls.mint_for_index(idx) != anc:
            return None
        return idx

    def _mint_anchor(self) -> str:
        n = self._counter % self.SPACE
        self._counter += self.STRIDE  # coprime stride so adjacent lines do not share prefixes
        chars = []
        for _ in range(5):
            chars.append(self.ALPHABET[n % self.BASE])
            n //= self.BASE
        return "".join(chars)

    def serve(self, text: str) -> Tuple[str, List[str]]:
        lines = text.splitlines()
        self._counter = self.START_COUNTER
        self._served.clear()
        self._line_to_anchor = []
        rendered: List[str] = []
        for idx, line in enumerate(lines):
            anc = self._mint_anchor()
            self._served[anc] = (idx, neighborhood_checksum(lines, idx))
            self._line_to_anchor.append(anc)
            rendered.append(f"{anc}|{line}")
        return "\n".join(rendered) + ("\n" if text.endswith("\n") else ""), list(self._line_to_anchor)

    @staticmethod
    def stateless_tokens_for_text(text: str) -> List[str]:
        lines = text.splitlines()
        return [f"{HashlineSession.mint_for_index(i)}.{neighborhood_checksum(lines, i)}" for i in range(len(lines))]

    def apply_batch(self, current_text: str, edits: List[Tuple[str, str, List[str]]]) -> EditOutcome:
        """Apply one or more (from_anchor, to_anchor, new_lines) atomically against pre-batch state."""
        lines = current_text.splitlines()
        trailing_nl = current_text.endswith("\n")
        resolved: List[Tuple[int, int, List[str]]] = []

        for anc_from, anc_to, new_lines in edits:
            if anc_from not in self._served or anc_to not in self._served:
                _, fresh = self.serve(current_text)
                return EditOutcome(False, "E_STALE_ANCHOR", current_text, False, fresh, "unknown or freed anchor")
            i0, cs0 = self._served[anc_from]
            i1, cs1 = self._served[anc_to]
            if i0 > i1:
                i0, i1 = i1, i0
                cs0, cs1 = cs1, cs0
            if i0 >= len(lines) or i1 >= len(lines):
                _, fresh = self.serve(current_text)
                return EditOutcome(False, "E_STALE_ANCHOR", current_text, False, fresh, "anchor out of bounds")
            if neighborhood_checksum(lines, i0) != cs0 or neighborhood_checksum(lines, i1) != cs1:
                _, fresh = self.serve(current_text)
                return EditOutcome(
                    False,
                    "E_STALE_ANCHOR",
                    current_text,
                    False,
                    fresh,
                    "line content changed on disk since served",
                )
            resolved.append((i0, i1, new_lines))

        # Check disjoint ranges before writing anything (atomic batch).
        sorted_ranges = sorted(resolved, key=lambda r: (r[0], r[1]))
        for prev, curr in zip(sorted_ranges, sorted_ranges[1:]):
            if prev[1] >= curr[0]:
                return EditOutcome(
                    False,
                    "E_BATCH_OVERLAP",
                    current_text,
                    False,
                    None,
                    f"overlapping ranges [{prev[0]}..{prev[1]}] and [{curr[0]}..{curr[1]}]",
                )

        # Apply bottom-up so indices remain exact.
        updated = list(lines)
        for i0, i1, new_lines in reversed(sorted_ranges):
            updated[i0 : i1 + 1] = new_lines

        new_text = "\n".join(updated) + ("\n" if trailing_nl else "")
        _, fresh = self.serve(new_text)
        return EditOutcome(True, "OK", new_text, False, fresh, "applied atomically")


def apply_str_replace(text: str, old: str, new: str, *, allow_first_match: bool) -> EditOutcome:
    count = text.count(old)
    if count == 0:
        return EditOutcome(False, "E_NOT_FOUND", text, False, None, "old substring not found")
    if count > 1 and not allow_first_match:
        return EditOutcome(False, "E_AMBIGUOUS_MATCH", text, False, None, f"matched {count} occurrences")
    updated = text.replace(old, new, 1)
    return EditOutcome(True, "OK", updated, False, None, f"replaced 1 of {count} matches")


def apply_line_number_patch(text: str, hunks: List[Tuple[int, int, List[str]]]) -> EditOutcome:
    """Naive 1-based inclusive line-range patcher without content checksums."""
    lines = text.splitlines()
    trailing_nl = text.endswith("\n")
    updated = list(lines)
    for start_1, end_1, new_lines in hunks:
        if start_1 < 1 or end_1 < start_1 or end_1 > len(updated):
            return EditOutcome(False, "E_LINE_OUT_OF_RANGE", text, False, None, "line index out of range")
        updated[start_1 - 1 : end_1] = new_lines
    new_text = "\n".join(updated) + ("\n" if trailing_nl else "")
    return EditOutcome(True, "OK", new_text, False, None, "applied by bare line number")


def apply_strict_unified_diff(text: str, start_1: int, expected_block: List[str], replacement_block: List[str]) -> EditOutcome:
    """Strict unified diff hunk applicator requiring exact line & context match at offset."""
    lines = text.splitlines()
    trailing_nl = text.endswith("\n")
    idx = start_1 - 1
    end = idx + len(expected_block)
    if idx < 0 or end > len(lines):
        return EditOutcome(False, "E_HUNK_OUT_OF_RANGE", text, False, None, "hunk out of bounds")
    if lines[idx:end] != expected_block:
        return EditOutcome(False, "E_HUNK_MISMATCH", text, False, None, "context/source lines did not match")
    updated = list(lines)
    updated[idx:end] = replacement_block
    new_text = "\n".join(updated) + ("\n" if trailing_nl else "")
    return EditOutcome(True, "OK", new_text, False, None, "strict hunk applied")


def _scenario_clean_single() -> Dict[str, Any]:
    """Scenario A: clean single-line edit changing retries 3 -> 5."""
    expected = SAMPLE_SOURCE.replace('"retries": 3', '"retries": 5')
    old_line = '    return {"mode": "prod", "retries": 3}'
    new_line = '    return {"mode": "prod", "retries": 5}'

    res_diff = apply_strict_unified_diff(SAMPLE_SOURCE, 2, [old_line], [new_line])
    res_sr = apply_str_replace(SAMPLE_SOURCE, old_line, new_line, allow_first_match=False)
    res_ln = apply_line_number_patch(SAMPLE_SOURCE, [(2, 2, [new_line])])

    sess = HashlineSession()
    served_text, anchors = sess.serve(SAMPLE_SOURCE)
    res_hl = sess.apply_batch(SAMPLE_SOURCE, [(anchors[1], anchors[1], [new_line])])

    return {
        "scenario": "A_clean_single_edit",
        "unified_diff": {"ok": res_diff.ok and res_diff.content == expected, "code": res_diff.code},
        "str_replace": {"ok": res_sr.ok and res_sr.content == expected, "code": res_sr.code},
        "line_number_patch": {"ok": res_ln.ok and res_ln.content == expected, "code": res_ln.code},
        "hashline_anchor": {"ok": res_hl.ok and res_hl.content == expected, "code": res_hl.code},
        "read_tokens_plain": approx_tokens(SAMPLE_SOURCE),
        "read_tokens_hashline": approx_tokens(served_text),
    }


def _scenario_stale_upstream_shift() -> Dict[str, Any]:
    """Scenario B: 3 lines inserted at top of file after model read line 2."""
    sess = HashlineSession()
    _, anchors = sess.serve(SAMPLE_SOURCE)
    target_anchor = anchors[1]  # originally line 2: return {"mode": "prod", "retries": 3}

    shifted = "# header 1\n# header 2\n# header 3\n" + SAMPLE_SOURCE
    new_line = '    return {"mode": "prod", "retries": 5}'
    expected_if_correct = shifted.replace('"retries": 3', '"retries": 5')

    res_ln = apply_line_number_patch(shifted, [(2, 2, [new_line])])
    ln_corrupted = res_ln.ok and (res_ln.content != expected_if_correct)

    res_diff = apply_strict_unified_diff(shifted, 2, ['    return {"mode": "prod", "retries": 3}'], [new_line])
    res_hl = sess.apply_batch(shifted, [(target_anchor, target_anchor, [new_line])])

    return {
        "scenario": "B_stale_upstream_shift",
        "line_number_patch": {"ok": res_ln.ok, "code": res_ln.code, "silent_corruption": ln_corrupted},
        "unified_diff": {"ok": res_diff.ok, "code": res_diff.code, "silent_corruption": False},
        "hashline_anchor": {
            "ok": res_hl.ok,
            "code": res_hl.code,
            "silent_corruption": False,
            "returned_fresh_anchors": bool(res_hl.fresh_anchors and len(res_hl.fresh_anchors) == len(shifted.splitlines())),
        },
    }


def _scenario_repeated_boilerplate() -> Dict[str, Any]:
    """Scenario C: target the SECOND identical `return {"status": "ok"}` in handle_beta."""
    target_old = '        return {"status": "ok"}'
    target_new = '        return {"status": "beta_empty"}'
    lines = SAMPLE_SOURCE.splitlines()
    beta_idx = lines.index("def handle_beta(req):") + 2  # 0-based index of handle_beta's return

    expected_lines = list(lines)
    expected_lines[beta_idx] = target_new
    expected = "\n".join(expected_lines) + "\n"

    res_sr_first = apply_str_replace(SAMPLE_SOURCE, target_old, target_new, allow_first_match=True)
    sr_first_corrupted = res_sr_first.ok and (res_sr_first.content != expected)

    res_sr_strict = apply_str_replace(SAMPLE_SOURCE, target_old, target_new, allow_first_match=False)

    sess = HashlineSession()
    _, anchors = sess.serve(SAMPLE_SOURCE)
    res_hl = sess.apply_batch(SAMPLE_SOURCE, [(anchors[beta_idx], anchors[beta_idx], [target_new])])

    return {
        "scenario": "C_repeated_boilerplate",
        "str_replace_first_match": {"ok": res_sr_first.ok, "code": res_sr_first.code, "silent_corruption": sr_first_corrupted},
        "str_replace_strict": {"ok": res_sr_strict.ok, "code": res_sr_strict.code, "silent_corruption": False},
        "hashline_anchor": {
            "ok": res_hl.ok and res_hl.content == expected,
            "code": res_hl.code,
            "silent_corruption": False,
        },
    }


def _scenario_whitespace_drift() -> Dict[str, Any]:
    """Scenario D: model recalls 6-space indent instead of 4-space indent on target line."""
    recalled_wrong_indent = '      return {"mode": "prod", "retries": 3}'
    replacement = '    return {"mode": "prod", "retries": 9}'
    expected = SAMPLE_SOURCE.replace('"retries": 3', '"retries": 9')

    res_sr = apply_str_replace(SAMPLE_SOURCE, recalled_wrong_indent, replacement, allow_first_match=False)
    res_diff = apply_strict_unified_diff(SAMPLE_SOURCE, 2, [recalled_wrong_indent], [replacement])

    # File also has trailing spaces added on disk after save; hashline checksum ignores trailing whitespace
    with_trailing_ws = SAMPLE_SOURCE.replace('"retries": 3}', '"retries": 3}   ')
    sess = HashlineSession()
    _, anchors = sess.serve(SAMPLE_SOURCE)
    res_hl = sess.apply_batch(with_trailing_ws, [(anchors[1], anchors[1], [replacement])])

    return {
        "scenario": "D_whitespace_drift",
        "str_replace": {"ok": res_sr.ok, "code": res_sr.code},
        "unified_diff": {"ok": res_diff.ok, "code": res_diff.code},
        "hashline_anchor": {"ok": res_hl.ok and res_hl.content == expected, "code": res_hl.code},
    }


def _scenario_multi_hunk() -> Dict[str, Any]:
    """Scenario E: edit line 2 (expand to 3 lines) AND line 18 (version = 2) in one turn."""
    lines = SAMPLE_SOURCE.splitlines()
    ver_idx = lines.index('    payload["version"] = 1')  # 0-based

    hunk1_new = [
        '    cfg = {"mode": "prod", "retries": 5}',
        '    cfg["timeout"] = 30',
        "    return cfg",
    ]
    hunk2_new = ['    payload["version"] = 2']

    expected_lines = list(lines)
    expected_lines[ver_idx : ver_idx + 1] = hunk2_new
    expected_lines[1:2] = hunk1_new
    expected = "\n".join(expected_lines) + "\n"

    # Naive top-down line_number_patch: hunk 1 shifts downstream line numbers by +2!
    res_ln = apply_line_number_patch(
        SAMPLE_SOURCE,
        [(2, 2, hunk1_new), (ver_idx + 1, ver_idx + 1, hunk2_new)],
    )
    ln_corrupted = res_ln.ok and (res_ln.content != expected)

    # Hashline atomic batch: applies disjoint ranges bottom-up cleanly.
    sess = HashlineSession()
    _, anchors = sess.serve(SAMPLE_SOURCE)
    res_hl = sess.apply_batch(
        SAMPLE_SOURCE,
        [
            (anchors[1], anchors[1], hunk1_new),
            (anchors[ver_idx], anchors[ver_idx], hunk2_new),
        ],
    )

    # Overlapping batch must be rejected atomically without touching content.
    sess_ov = HashlineSession()
    _, ov_anchors = sess_ov.serve(SAMPLE_SOURCE)
    res_ov = sess_ov.apply_batch(
        SAMPLE_SOURCE,
        [
            (ov_anchors[1], ov_anchors[3], ["    pass"]),
            (ov_anchors[2], ov_anchors[4], ["    pass"]),
        ],
    )

    return {
        "scenario": "E_multi_hunk_batch",
        "line_number_patch_top_down": {"ok": res_ln.ok, "code": res_ln.code, "silent_corruption": ln_corrupted},
        "hashline_atomic_batch": {"ok": res_hl.ok and res_hl.content == expected, "code": res_hl.code},
        "hashline_overlap_guard": {
            "ok": res_ov.ok,
            "code": res_ov.code,
            "content_unchanged": res_ov.content == SAMPLE_SOURCE,
        },
    }


def _scenario_token_overhead_tradeoff() -> Dict[str, Any]:
    """Scenario F: measure read-side anchor token tax on short dense file."""
    short_file = "\n".join(f"x{i} = {i}" for i in range(40)) + "\n"
    sess = HashlineSession()
    served, _ = sess.serve(short_file)
    plain_tok = approx_tokens(short_file)
    hash_tok = approx_tokens(served)
    overhead_pct = round((hash_tok - plain_tok) * 100.0 / plain_tok, 2)
    return {
        "scenario": "F_short_dense_file_token_overhead",
        "lines": 40,
        "plain_tokens": plain_tok,
        "hashline_tokens": hash_tok,
        "read_overhead_pct": overhead_pct,
    }


def run_benchmark() -> Dict[str, Any]:
    return {
        "tool": "edit-format-reliability-bench",
        "scenarios": [
            _scenario_clean_single(),
            _scenario_stale_upstream_shift(),
            _scenario_repeated_boilerplate(),
            _scenario_whitespace_drift(),
            _scenario_multi_hunk(),
            _scenario_token_overhead_tradeoff(),
        ],
    }


def run_selftest() -> Dict[str, Any]:
    s_a = _scenario_clean_single()
    s_b = _scenario_stale_upstream_shift()
    s_c = _scenario_repeated_boilerplate()
    s_d = _scenario_whitespace_drift()
    s_e = _scenario_multi_hunk()
    s_f = _scenario_token_overhead_tradeoff()

    checks: List[Tuple[str, bool, str]] = [
        (
            "01_clean_single_edit_all_four_succeed",
            all(s_a[k]["ok"] for k in ("unified_diff", "str_replace", "line_number_patch", "hashline_anchor")),
            f"A={ {k: s_a[k]['ok'] for k in ('unified_diff', 'str_replace', 'line_number_patch', 'hashline_anchor')} }",
        ),
        (
            "02_stale_shift_line_number_patch_silently_corrupts",
            s_b["line_number_patch"]["ok"] is True and s_b["line_number_patch"]["silent_corruption"] is True,
            f"line_number_patch={s_b['line_number_patch']}",
        ),
        (
            "03_stale_shift_hashline_refuses_E_STALE_ANCHOR_with_fresh_anchors",
            (
                s_b["hashline_anchor"]["ok"] is False
                and s_b["hashline_anchor"]["code"] == "E_STALE_ANCHOR"
                and s_b["hashline_anchor"]["returned_fresh_anchors"] is True
            ),
            f"hashline_anchor={s_b['hashline_anchor']}",
        ),
        (
            "04_repeated_boilerplate_first_match_str_replace_silently_corrupts",
            s_c["str_replace_first_match"]["ok"] is True and s_c["str_replace_first_match"]["silent_corruption"] is True,
            f"str_replace_first_match={s_c['str_replace_first_match']}",
        ),
        (
            "05_repeated_boilerplate_strict_str_replace_rejects_ambiguous",
            s_c["str_replace_strict"]["ok"] is False and s_c["str_replace_strict"]["code"] == "E_AMBIGUOUS_MATCH",
            f"str_replace_strict={s_c['str_replace_strict']}",
        ),
        (
            "06_repeated_boilerplate_hashline_targets_exact_copy",
            s_c["hashline_anchor"]["ok"] is True and s_c["hashline_anchor"]["silent_corruption"] is False,
            f"hashline_anchor={s_c['hashline_anchor']}",
        ),
        (
            "07_whitespace_drift_breaks_str_replace_and_unified_diff",
            (
                s_d["str_replace"]["ok"] is False
                and s_d["str_replace"]["code"] == "E_NOT_FOUND"
                and s_d["unified_diff"]["ok"] is False
                and s_d["unified_diff"]["code"] == "E_HUNK_MISMATCH"
            ),
            f"sr={s_d['str_replace']} diff={s_d['unified_diff']}",
        ),
        (
            "08_whitespace_drift_succeeds_with_hashline_anchor",
            s_d["hashline_anchor"]["ok"] is True and s_d["hashline_anchor"]["code"] == "OK",
            f"hashline_anchor={s_d['hashline_anchor']}",
        ),
        (
            "09_multi_hunk_top_down_line_number_patch_silently_corrupts",
            s_e["line_number_patch_top_down"]["ok"] is True and s_e["line_number_patch_top_down"]["silent_corruption"] is True,
            f"line_number_patch_top_down={s_e['line_number_patch_top_down']}",
        ),
        (
            "10_multi_hunk_hashline_batch_applies_disjoint_atomically",
            s_e["hashline_atomic_batch"]["ok"] is True and s_e["hashline_atomic_batch"]["code"] == "OK",
            f"hashline_atomic_batch={s_e['hashline_atomic_batch']}",
        ),
        (
            "11_multi_hunk_hashline_rejects_overlap_E_BATCH_OVERLAP",
            (
                s_e["hashline_overlap_guard"]["ok"] is False
                and s_e["hashline_overlap_guard"]["code"] == "E_BATCH_OVERLAP"
                and s_e["hashline_overlap_guard"]["content_unchanged"] is True
            ),
            f"hashline_overlap_guard={s_e['hashline_overlap_guard']}",
        ),
        (
            "12_token_overhead_tradeoff_quantified_on_short_dense_file",
            s_f["hashline_tokens"] > s_f["plain_tokens"] and s_f["read_overhead_pct"] > 20.0,
            f"plain={s_f['plain_tokens']} hashline={s_f['hashline_tokens']} overhead={s_f['read_overhead_pct']}%",
        ),
    ]

    # 13..28: Real file CLI, UTF-8 BOM/CRLF, stateless tokens, path-escape guard, and repo replay checks
    def _quiet_cli(cli_argv: List[str]) -> Tuple[int, Dict[str, Any]]:
        buf_out = io.StringIO()
        buf_err = io.StringIO()
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            try:
                rc = main(cli_argv)
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 2
        raw_s = buf_out.getvalue().strip()
        parsed: Dict[str, Any] = {}
        if raw_s.startswith("{"):
            try:
                parsed = json.loads(raw_s)
            except Exception:
                parsed = {}
        return rc, parsed

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)

        # 13. Real-file `serve` + `apply-hashline` with `--session` preserves UTF-8 BOM + CRLF bytes
        bom_f = tmp / "bom_crlf.py"
        bom_f.write_bytes(b"\xef\xbb\xbfdef f():\r\n    return 1\r\n")
        sess_f = tmp / "sess13.json"
        rc13a, j13a = _quiet_cli(["serve", str(bom_f), "--session", str(sess_f), "--json"])
        anc13 = (j13a.get("anchors") or ["", ""])[1]
        rc13b, j13b = _quiet_cli([
            "apply-hashline", str(bom_f), "--session", str(sess_f),
            "--edits-json", json.dumps([{"from": anc13, "to": anc13, "lines": ["    return 99"]}]),
            "--json",
        ])
        checks.append((
            "13_file_serve_apply_preserves_utf8_bom_and_crlf",
            rc13a == 0 and rc13b == 0 and bom_f.read_bytes() == b"\xef\xbb\xbfdef f():\r\n    return 99\r\n",
            f"rc=({rc13a},{rc13b}) ok={j13b.get('ok')}",
        ))

        # 14. Stateless `<anc>.<cs8>` anchor roundtrip without `--session`
        st_f = tmp / "stateless.mjs"
        st_f.write_text("export const A = 1;\nexport const B = 2;\nexport const C = 3;\n", encoding="utf-8", newline="\n")
        rc14a, j14a = _quiet_cli(["serve", str(st_f), "--json"])
        tok14 = (j14a.get("stateless_anchors") or ["", ""])[1]
        rc14b, _ = _quiet_cli([
            "apply-hashline", str(st_f),
            "--edits-json", json.dumps([{"from": tok14, "to": tok14, "lines": ["export const B = 20;"]}]),
            "--json",
        ])
        checks.append((
            "14_stateless_anchor_token_apply_without_session",
            rc14a == 0 and rc14b == 0 and "export const B = 20;" in st_f.read_text(encoding="utf-8"),
            f"rc=({rc14a},{rc14b}) tok={tok14}",
        ))

        # 15. Windowed `serve --start-line 2 --end-line 3` returns exact window slice tokens targeting true file indices
        win_f = tmp / "window.py"
        win_f.write_text("L1 = 1\nL2 = 2\nL3 = 3\nL4 = 4\n", encoding="utf-8", newline="\n")
        rc15a, j15a = _quiet_cli(["serve", str(win_f), "--start-line", "2", "--end-line", "3", "--json"])
        wtoks = j15a.get("stateless_anchors") or []
        rc15b, _ = _quiet_cli([
            "apply-hashline", str(win_f),
            "--edits-json", json.dumps([{"from": wtoks[1], "to": wtoks[1], "lines": ["L3 = 300"]}]),
            "--json",
        ]) if len(wtoks) == 2 else (2, {})
        checks.append((
            "15_windowed_serve_slices_true_file_indices",
            rc15a == 0 and len(wtoks) == 2 and rc15b == 0 and win_f.read_text(encoding="utf-8").splitlines()[2] == "L3 = 300",
            f"len={len(wtoks)} rc15b={rc15b}",
        ))

        # 16. Stale file shift on disk (including colliding blank lines!) returns `E_STALE_ANCHOR` + `fresh_anchors` without modifying file
        stale_f = tmp / "stale.py"
        stale_f.write_text("\n\n\na = 1\n", encoding="utf-8", newline="\n")
        wt_gitfile = tmp / ".git"
        real_gitdir = tmp / "real_wt_gitdir"
        real_gitdir.mkdir()
        wt_gitfile.write_text(f"gitdir: {real_gitdir}\n", encoding="utf-8")
        sess16 = tmp / ".git" / "sess16.json"
        _, j16s = _quiet_cli(["serve", str(stale_f), "--session", str(sess16), "--json"])
        anc16 = (j16s.get("anchors") or ["", "", ""])[2]  # blank line colliding with line 0 after 2-line shift!
        shifted16 = "# prepended 1\n# prepended 2\n\n\n\na = 1\n"
        stale_f.write_text(shifted16, encoding="utf-8", newline="\n")
        rc16, j16 = _quiet_cli([
            "apply-hashline", str(stale_f), "--session", str(sess16),
            "--edits-json", json.dumps([{"from": anc16, "to": anc16, "lines": ["b = 999"]}]),
            "--json",
        ])
        checks.append((
            "16_file_stale_anchor_blank_line_shift_and_worktree_gitfile_session",
            rc16 == 1 and j16.get("code") == "E_STALE_ANCHOR" and bool(j16.get("fresh_anchors")) and stale_f.read_text(encoding="utf-8") == shifted16 and (real_gitdir / "sess16.json").is_file(),
            f"rc={rc16} code={j16.get('code')}",
        ))

        # 17. Overlapping batch on disk returns `E_BATCH_OVERLAP` without modifying file
        ov_f = tmp / "overlap.py"
        ov_orig = "x1 = 1\nx2 = 2\nx3 = 3\nx4 = 4\n"
        ov_f.write_text(ov_orig, encoding="utf-8", newline="\n")
        _, j17s = _quiet_cli(["serve", str(ov_f), "--json"])
        st17 = j17s.get("stateless_anchors") or []
        rc17, j17 = _quiet_cli([
            "apply-hashline", str(ov_f),
            "--edits-json", json.dumps([
                {"from": st17[0], "to": st17[2], "lines": ["# a"]},
                {"from": st17[1], "to": st17[3], "lines": ["# b"]},
            ]),
            "--json",
        ])
        checks.append((
            "17_file_batch_overlap_atomic_rollback",
            rc17 == 1 and j17.get("code") == "E_BATCH_OVERLAP" and ov_f.read_text(encoding="utf-8") == ov_orig,
            f"rc={rc17} code={j17.get('code')}",
        ))

        # 18. `apply-str-replace --strict` rejects ambiguous match (`E_AMBIGUOUS_MATCH`), then succeeds on unique match
        sr_f = tmp / "sr.py"
        sr_f.write_text("    block = blocks.pop(0)\n    x = 1\n    block = blocks.pop(0)\n", encoding="utf-8", newline="\n")
        rc18a, j18a = _quiet_cli([
            "apply-str-replace", str(sr_f), "--old", "    block = blocks.pop(0)", "--new", "    pass", "--strict", "--json",
        ])
        rc18b, j18b = _quiet_cli([
            "apply-str-replace", str(sr_f), "--old", "    x = 1", "--new", "    x = 2", "--strict", "--json",
        ])
        checks.append((
            "18_cli_apply_str_replace_strict_vs_unique",
            rc18a == 1 and j18a.get("code") == "E_AMBIGUOUS_MATCH" and rc18b == 0 and "x = 2" in sr_f.read_text(encoding="utf-8"),
            f"amb={j18a.get('code')} ok={j18b.get('code')}",
        ))

        # 19. `apply-str-replace` missing substring returns `E_NOT_FOUND` (`rc=1`)
        rc19, j19 = _quiet_cli(["apply-str-replace", str(sr_f), "--old", "NO_SUCH_LINE", "--new", "y", "--strict", "--json"])
        checks.append((
            "19_cli_apply_str_replace_not_found",
            rc19 == 1 and j19.get("code") == "E_NOT_FOUND",
            f"rc={rc19} code={j19.get('code')}",
        ))

        # 20. Out-of-root symlink / NTFS junction blocked (`E_PATH_ESCAPE`) across `serve` and `apply-str-replace`
        ws_root = tmp / "ws_guarded"
        ws_root.mkdir()
        (ws_root / "inside.py").write_text("A = 1\nB = 2\nC = 3\nD = 4\nE = 5\nF = 6\n", encoding="utf-8")
        ext_root = tmp / "ext_outside"
        ext_root.mkdir()
        (ext_root / "secret.py").write_text("S = 1\n", encoding="utf-8")
        esc_link = ws_root / "link_out"
        linked20 = False
        if os.name == "nt":
            cp20 = subprocess.run(["cmd", "/c", "mklink", "/J", str(esc_link), str(ext_root)], capture_output=True)
            linked20 = cp20.returncode == 0
        else:
            os.symlink(str(ext_root), str(esc_link), target_is_directory=True)
            linked20 = True
        rc20a, j20a = _quiet_cli(["serve", str(esc_link / "secret.py"), "--repo-root", str(ws_root), "--json"])
        rc20b, j20b = _quiet_cli(["apply-str-replace", str(esc_link / "secret.py"), "--old", "S = 1", "--new", "S = 2", "--repo-root", str(ws_root), "--json"])
        rc20c, j20c = _quiet_cli(["--replay-repo", str(ws_root), "--json"])
        if os.name == "nt" and esc_link.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(esc_link)], capture_output=True)
        elif esc_link.is_symlink():
            esc_link.unlink()
        checks.append((
            "20_symlink_and_ntfs_junction_path_escape_blocked",
            linked20 and rc20a == 2 and j20a.get("code") == "E_PATH_ESCAPE" and rc20b == 2 and j20b.get("code") == "E_PATH_ESCAPE" and rc20c == 2 and j20c.get("code") == "E_PATH_ESCAPE",
            f"rc=({rc20a},{rc20b},{rc20c})",
        ))

        # 21. `--replay-repo` non-destructive multi-file replay across Python + ESM `.mjs` files
        rep_ws = tmp / "replay_ws"
        rep_ws.mkdir()
        for idx_f, ext in enumerate((".py", ".mjs", ".js")):
            (rep_ws / f"mod_{idx_f}{ext}").write_text(
                "\n".join([f"line_{k} = {k}" for k in range(12)] + ["dup_stmt = 1", "mid = 2", "dup_stmt = 1"]) + "\n",
                encoding="utf-8",
            )
        rc21, j21 = _quiet_cli(["--replay-repo", str(rep_ws), "--json"])
        checks.append((
            "21_replay_repo_multi_file_zero_hashline_corruption",
            rc21 == 0 and j21.get("files_tested") == 3 and j21.get("hashline_silent_corruptions") == 0 and j21.get("line_number_silent_corruptions", 0) >= 3,
            f"files={j21.get('files_tested')} ln_corrupt={j21.get('line_number_silent_corruptions')}",
        ))

        # 22. Modular inverse O(1) anchor index roundtrip up to 100,000-line files
        ok22 = all(HashlineSession.decode_anchor_index(HashlineSession.mint_for_index(ix)) == ix for ix in (0, 1, 13, 4500, 50000, 99999))
        checks.append(("22_modular_inverse_large_file_anchor_roundtrip", ok22, f"ok={ok22}"))

        # 23. Bare 5-char anchor without `--session` or `.checksum` fails closed (`E_STALE_ANCHOR`)
        bare_anc = HashlineSession.mint_for_index(0)
        rc23, j23 = _quiet_cli([
            "apply-hashline", str(st_f),
            "--edits-json", json.dumps([{"from": bare_anc, "to": bare_anc, "lines": ["// no checksum"]}]),
            "--json",
        ])
        checks.append((
            "23_bare_anchor_without_session_or_checksum_refused",
            rc23 == 1 and j23.get("code") == "E_STALE_ANCHOR",
            f"rc={rc23} code={j23.get('code')}",
        ))

        # 24. Malformed `--edits-json` returns `E_INVALID_EDITS` (`rc=2`)
        rc24, j24 = _quiet_cli(["apply-hashline", str(st_f), "--edits-json", "{not_a_list", "--json"])
        checks.append((
            "24_malformed_edits_json_exit_2",
            rc24 == 2 and j24.get("code") == "E_INVALID_EDITS",
            f"rc={rc24} code={j24.get('code')}",
        ))

        # 25. Missing target file returns `E_FILE_NOT_FOUND` (`rc=1`)
        rc25, j25 = _quiet_cli(["serve", str(tmp / "no_such_file.py"), "--json"])
        checks.append((
            "25_missing_file_returns_error",
            rc25 == 1 and j25.get("code") == "E_FILE_NOT_FOUND",
            f"rc={rc25} code={j25.get('code')}",
        ))

        # 26. Invalid `--start-line` / `--end-line` range (`start > end`) returns `E_LINE_OUT_OF_RANGE` (`rc=2`)
        rc26, j26 = _quiet_cli(["serve", str(win_f), "--start-line", "4", "--end-line", "2", "--json"])
        checks.append((
            "26_invalid_window_range_exit_2",
            rc26 == 2 and j26.get("code") == "E_LINE_OUT_OF_RANGE",
            f"rc={rc26} code={j26.get('code')}",
        ))

        # 27. Sequential multi-turn `--session` persistence updates session anchors cleanly across 2 consecutive edits
        seq_f = tmp / "seq.py"
        seq_f.write_text("v1 = 1\nv2 = 2\n", encoding="utf-8", newline="\n")
        sess27 = tmp / "sess27.json"
        _, j27_0 = _quiet_cli(["serve", str(seq_f), "--session", str(sess27), "--json"])
        a0 = (j27_0.get("anchors") or [""])[0]
        rc27_1, j27_1 = _quiet_cli([
            "apply-hashline", str(seq_f), "--session", str(sess27),
            "--edits-json", json.dumps([{"from": a0, "to": a0, "lines": ["v1 = 10", "v1b = 11"]}]),
            "--json",
        ])
        a_last = (j27_1.get("fresh_anchors") or [""])[-1]
        rc27_2, _ = _quiet_cli([
            "apply-hashline", str(seq_f), "--session", str(sess27),
            "--edits-json", json.dumps([{"from": a_last, "to": a_last, "lines": ["v2 = 20"]}]),
            "--json",
        ])
        checks.append((
            "27_sequential_multi_turn_session_refresh",
            rc27_1 == 0 and rc27_2 == 0 and seq_f.read_text(encoding="utf-8").splitlines() == ["v1 = 10", "v1b = 11", "v2 = 20"],
            f"rc=({rc27_1},{rc27_2})",
        ))

        # 28. Zero-argument CLI invocation returns exit code 2
        rc28, _ = _quiet_cli([])
        checks.append(("28_cli_zero_args_exit_2", rc28 == 2, f"rc={rc28}"))

        # 29. Top-level --json / --json-out before subcommands (serve, apply-hashline, replay-repo)
        f29 = tmp / "top_flag.ts"
        f29.write_text("export const a = 1;\nexport const b = 2;\nexport const c = 3;\nexport const d = 4;\nexport const e = 5;\nexport const f = 6;\n", encoding="utf-8")
        rc29_srv, j29_srv = _quiet_cli(["--json", "serve", str(f29)])
        st29 = (j29_srv.get("stateless_anchors") or [""])[0]
        rc29_ap, j29_ap = _quiet_cli([
            "--json", "apply-hashline", str(f29),
            "--edits-json", json.dumps([{"from": st29, "to": st29, "lines": ["export const a = 10;"]}]),
        ])
        checks.append((
            "29_top_level_json_before_subcommands",
            rc29_srv == 0 and rc29_ap == 0 and j29_ap.get("ok") is True and "a = 10;" in f29.read_text(encoding="utf-8"),
            f"srv={rc29_srv} ap={rc29_ap}",
        ))

        # 30. Pure .svelte and .vue SFC directory supported by `--json replay-repo`
        sfc_dir = tmp / "sfc_dir"
        sfc_dir.mkdir()
        (sfc_dir / "Card.svelte").write_text(
            "<script lang=\"ts\">\n  export let title = 'Card';\n  export let active = false;\n</script>\n<div class:active>\n  <h2>{title}</h2>\n</div>\n",
            encoding="utf-8",
        )
        (sfc_dir / "Panel.vue").write_text(
            "<script setup lang=\"ts\">\nconst msg = 'Panel';\nconst open = true;\n</script>\n<template>\n  <section v-if=\"open\">{{ msg }}</section>\n</template>\n",
            encoding="utf-8",
        )
        rc30, j30 = _quiet_cli(["--json", "replay-repo", str(sfc_dir)])
        checks.append((
            "30_svelte_and_vue_sfc_replay_supported",
            rc30 == 0 and j30.get("ok") is True and j30.get("files_tested") == 2 and j30.get("hashline_silent_corruptions") == 0,
            f"rc={rc30} j={j30}",
        ))

        # 31. Cross-file `--session` misuse blocked with E_SESSION_FILE_MISMATCH (rc=2)
        fa31 = tmp / "A.svelte"
        fb31 = tmp / "B.svelte"
        fa31.write_text("<script>\n  let x = 1;\n</script>\n<p>{x}</p>\n", encoding="utf-8")
        fb31.write_text("<script>\n  let x = 1;\n</script>\n<span>{x}</span>\n", encoding="utf-8")
        sess31 = tmp / "sess31.json"
        _, j31_s = _quiet_cli(["--json", "serve", str(fa31), "--session", str(sess31)])
        anc31 = (j31_s.get("anchors") or ["", ""])[1]
        rc31_mis, j31_mis = _quiet_cli([
            "--json", "apply-hashline", str(fb31), "--session", str(sess31),
            "--edits-json", json.dumps([{"from": anc31, "to": anc31, "lines": ["  let x = 9;"]}]),
        ])
        checks.append((
            "31_cross_file_session_mismatch_blocked",
            rc31_mis == 2 and j31_mis.get("code") == "E_SESSION_FILE_MISMATCH" and "x = 1" in fb31.read_text(encoding="utf-8"),
            f"rc={rc31_mis} code={j31_mis.get('code')}",
        ))

        # 32. Root symlink / NTFS junction passed to replay-repo fails closed with E_PATH_ESCAPE (rc=2)
        ext32 = tmp / "outside32"
        ext32.mkdir()
        junc32 = tmp / "junc_root32"
        made32 = False
        if os.name == "nt":
            made32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc32), str(ext32)], capture_output=True).returncode == 0
        else:
            os.symlink(str(ext32), str(junc32), target_is_directory=True)
            made32 = True
        rc32, j32 = _quiet_cli(["--json", "replay-repo", str(junc32)]) if made32 else (2, {"code": "E_PATH_ESCAPE"})
        if made32:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(junc32)], capture_output=True)
            else:
                junc32.unlink(missing_ok=True)
        checks.append((
            "32_replay_repo_root_junction_escape_blocked",
            (not made32) or (rc32 == 2 and j32.get("code") == "E_PATH_ESCAPE"),
            f"made={made32} rc={rc32} code={j32.get('code')}",
        ))

    tests = [{"name": name, "passed": bool(ok), "detail": detail} for name, ok, detail in checks]
    passed = sum(1 for t in tests if t["passed"])
    return {
        "tool": "edit-format-reliability-bench",
        "total": len(tests),
        "passed": passed,
        "failed": len(tests) - passed,
        "all_passed": passed == len(tests),
        "tests": tests,
        "benchmark": run_benchmark()["scenarios"],
    }


REPLAY_SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    "dist", "build", ".pytest_cache", ".svelte-kit", ".turbo", ".next", "coverage",
}
REPLAY_EXTS = (".py", ".mjs", ".js", ".ts", ".mts", ".cts", ".cjs", ".tsx", ".jsx", ".svelte", ".vue")


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(str(path)))


def _check_path_within_root(target_path: Path, repo_root: Optional[str]) -> Optional[str]:
    if not repo_root:
        return None
    try:
        root_abs = Path(os.path.abspath(repo_root))
        root_real = root_abs.resolve()
        targ_abs = Path(os.path.abspath(str(target_path)))
        try:
            rel = targ_abs.relative_to(root_abs)
        except ValueError:
            # Also check resolved path if caller passed a symlinked root alias (e.g. macOS /var -> /private/var)
            targ_real = targ_abs.resolve()
            try:
                targ_real.relative_to(root_real)
                return None
            except ValueError:
                return f"path {target_path} escapes repo root {repo_root}"
        cur = root_abs
        for part in rel.parts:
            cur = cur / part
            if _is_link_or_junction(cur):
                try:
                    cur.resolve().relative_to(root_real)
                except ValueError:
                    return f"symlink/junction {cur} escapes repo root {repo_root}"
        try:
            targ_abs.resolve().relative_to(root_real)
        except ValueError:
            return f"resolved path {target_path} escapes repo root {repo_root}"
    except OSError as exc:
        return f"cannot validate path containment: {exc}"
    return None


def _read_file_preserving_meta(file_path: Path) -> Tuple[str, bool, str]:
    raw = file_path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    body = raw[3:] if has_bom else raw
    eol = "\r\n" if b"\r\n" in body else "\n"
    text = body.decode("utf-8")
    lines = text.splitlines()
    trailing_nl = text.endswith("\n") or text.endswith("\r")
    norm_text = "\n".join(lines) + ("\n" if trailing_nl else "")
    return norm_text, has_bom, eol


def _write_file_preserving_meta(file_path: Path, norm_text: str, has_bom: bool, eol: str) -> None:
    lines = norm_text.splitlines()
    trailing_nl = norm_text.endswith("\n")
    joined = eol.join(lines) + (eol if trailing_nl else "")
    payload = (b"\xef\xbb\xbf" if has_bom else b"") + joined.encode("utf-8")
    file_path.write_bytes(payload)


def _resolve_session_path(raw_session: str) -> Path:
    """Resolve session paths even when routed through a linked `git worktree` `.git` pointer file."""
    sp = Path(os.path.abspath(raw_session))
    parts = sp.parts
    cur = Path(parts[0])
    for idx in range(1, len(parts) - 1):
        cur = cur / parts[idx]
        if cur.name == ".git" and cur.is_file():
            try:
                first = cur.read_text(encoding="utf-8-sig").splitlines()[0].strip()
            except (OSError, IndexError, UnicodeDecodeError):
                first = ""
            if first.lower().startswith("gitdir:"):
                gdir_raw = first.split(":", 1)[1].strip()
                gdir = Path(gdir_raw) if os.path.isabs(gdir_raw) else (cur.parent / gdir_raw).resolve()
                return gdir.joinpath(*parts[idx + 1 :])
    return sp


def _emit_result(payload: Dict[str, Any], as_json: bool, json_out: str = "") -> None:
    rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    if json_out:
        out_p = Path(json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered + "\n", encoding="utf-8")
    if as_json:
        print(rendered)
    else:
        print(f"[{payload.get('code', 'INFO')}] ok={payload.get('ok')} {payload.get('detail', '')}".strip())


def _cmd_serve(args: argparse.Namespace) -> int:
    fp = Path(args.file)
    esc = _check_path_within_root(fp, args.repo_root)
    if esc:
        _emit_result({"ok": False, "code": "E_PATH_ESCAPE", "detail": esc}, args.json, args.json_out)
        return 2
    if not fp.is_file():
        _emit_result({"ok": False, "code": "E_FILE_NOT_FOUND", "detail": f"file not found: {fp}"}, args.json, args.json_out)
        return 1
    try:
        norm_text, has_bom, eol = _read_file_preserving_meta(fp)
    except (OSError, UnicodeDecodeError) as exc:
        _emit_result({"ok": False, "code": "E_READ_ERROR", "detail": str(exc)}, args.json, args.json_out)
        return 1

    sess = HashlineSession()
    _, all_anchors = sess.serve(norm_text)
    all_lines = norm_text.splitlines()
    all_stateless = HashlineSession.stateless_tokens_for_text(norm_text)

    total = len(all_lines)
    s_1 = 1 if args.start_line is None else args.start_line
    e_1 = total if args.end_line is None else args.end_line
    if s_1 < 1 or (total > 0 and (e_1 < s_1 or s_1 > total)):
        _emit_result(
            {"ok": False, "code": "E_LINE_OUT_OF_RANGE", "detail": f"invalid window {s_1}..{e_1} for {total} lines"},
            args.json,
            args.json_out,
        )
        return 2
    e_clamped = min(total, e_1)
    win_anchors = all_anchors[s_1 - 1 : e_clamped] if total > 0 else []
    win_stateless = all_stateless[s_1 - 1 : e_clamped] if total > 0 else []
    win_rendered = "\n".join(f"{all_anchors[i]}|{all_lines[i]}" for i in range(s_1 - 1, e_clamped))

    if args.session:
        sp = _resolve_session_path(args.session)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(
            json.dumps(
                {
                    "file": str(fp.resolve()),
                    "has_bom": has_bom,
                    "eol": eol,
                    "served": {anc: [idx, cs] for anc, (idx, cs) in sess._served.items()},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    payload = {
        "ok": True,
        "code": "OK",
        "file": str(fp),
        "total_lines": total,
        "start_line": s_1,
        "end_line": e_clamped,
        "has_bom": has_bom,
        "eol": "CRLF" if eol == "\r\n" else "LF",
        "anchors": win_anchors,
        "stateless_anchors": win_stateless,
        "rendered": win_rendered,
    }
    if args.json or args.json_out:
        _emit_result(payload, args.json, args.json_out)
    else:
        print(win_rendered)
    return 0


def _cmd_apply_hashline(args: argparse.Namespace) -> int:
    fp = Path(args.file)
    esc = _check_path_within_root(fp, args.repo_root)
    if esc:
        _emit_result({"ok": False, "code": "E_PATH_ESCAPE", "detail": esc}, args.json, args.json_out)
        return 2
    if not fp.is_file():
        _emit_result({"ok": False, "code": "E_FILE_NOT_FOUND", "detail": f"file not found: {fp}"}, args.json, args.json_out)
        return 1
    try:
        raw_edits = json.loads(args.edits_json)
    except Exception as exc:
        _emit_result({"ok": False, "code": "E_INVALID_EDITS", "detail": f"invalid JSON: {exc}"}, args.json, args.json_out)
        return 2
    if not isinstance(raw_edits, list) or not raw_edits:
        _emit_result({"ok": False, "code": "E_INVALID_EDITS", "detail": "edits must be a non-empty JSON array"}, args.json, args.json_out)
        return 2

    try:
        norm_text, has_bom, eol = _read_file_preserving_meta(fp)
    except (OSError, UnicodeDecodeError) as exc:
        _emit_result({"ok": False, "code": "E_READ_ERROR", "detail": str(exc)}, args.json, args.json_out)
        return 1

    sess = HashlineSession()
    if args.session:
        sp = _resolve_session_path(args.session)
        if not sp.is_file():
            _emit_result({"ok": False, "code": "E_INVALID_SESSION", "detail": f"session not found: {sp}"}, args.json, args.json_out)
            return 2
        try:
            sdata = json.loads(sp.read_text(encoding="utf-8"))
            bound_file = str(sdata.get("file") or "")
            if bound_file and Path(bound_file).resolve() != fp.resolve():
                _emit_result(
                    {
                        "ok": False,
                        "code": "E_SESSION_FILE_MISMATCH",
                        "detail": f"session bound to {Path(bound_file).name}, cannot apply to {fp.name}",
                    },
                    args.json,
                    args.json_out,
                )
                return 2
            for anc, pair in (sdata.get("served") or {}).items():
                sess._served[str(anc)] = (int(pair[0]), str(pair[1]))
        except Exception as exc:
            _emit_result({"ok": False, "code": "E_INVALID_SESSION", "detail": f"corrupt session: {exc}"}, args.json, args.json_out)
            return 2

    parsed_batch: List[Tuple[str, str, List[str]]] = []
    for item in raw_edits:
        if not isinstance(item, dict) or "from" not in item or "to" not in item or not isinstance(item.get("lines"), list):
            _emit_result({"ok": False, "code": "E_INVALID_EDITS", "detail": "each edit requires from, to, lines[]"}, args.json, args.json_out)
            return 2
        tok_from = str(item["from"])
        tok_to = str(item["to"])
        new_lines = [str(x) for x in item["lines"]]
        for tok in (tok_from, tok_to):
            if "." in tok:
                anc_part, cs_part = tok.split(".", 1)
                idx_dec = HashlineSession.decode_anchor_index(anc_part)
                if idx_dec is not None and len(cs_part) == 8:
                    sess._served[tok] = (idx_dec, cs_part)
        parsed_batch.append((tok_from, tok_to, new_lines))

    outcome = sess.apply_batch(norm_text, parsed_batch)
    if not outcome.ok:
        fresh_st = HashlineSession.stateless_tokens_for_text(norm_text) if outcome.fresh_anchors else None
        _emit_result(
            {
                "ok": False,
                "code": outcome.code,
                "detail": outcome.detail,
                "fresh_anchors": outcome.fresh_anchors,
                "stateless_anchors": fresh_st,
            },
            args.json,
            args.json_out,
        )
        return 1

    _write_file_preserving_meta(fp, outcome.content, has_bom, eol)
    if args.session:
        sp = _resolve_session_path(args.session)
        sp.write_text(
            json.dumps(
                {
                    "file": str(fp.resolve()),
                    "has_bom": has_bom,
                    "eol": eol,
                    "served": {anc: [idx, cs] for anc, (idx, cs) in sess._served.items()},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    _emit_result(
        {
            "ok": True,
            "code": "OK",
            "detail": outcome.detail,
            "fresh_anchors": outcome.fresh_anchors,
            "stateless_anchors": HashlineSession.stateless_tokens_for_text(outcome.content),
        },
        args.json,
        args.json_out,
    )
    return 0


def _cmd_apply_str_replace(args: argparse.Namespace) -> int:
    fp = Path(args.file)
    esc = _check_path_within_root(fp, args.repo_root)
    if esc:
        _emit_result({"ok": False, "code": "E_PATH_ESCAPE", "detail": esc}, args.json, args.json_out)
        return 2
    if not fp.is_file():
        _emit_result({"ok": False, "code": "E_FILE_NOT_FOUND", "detail": f"file not found: {fp}"}, args.json, args.json_out)
        return 1
    try:
        norm_text, has_bom, eol = _read_file_preserving_meta(fp)
    except (OSError, UnicodeDecodeError) as exc:
        _emit_result({"ok": False, "code": "E_READ_ERROR", "detail": str(exc)}, args.json, args.json_out)
        return 1

    outcome = apply_str_replace(norm_text, args.old, args.new, allow_first_match=not args.strict)
    if not outcome.ok:
        _emit_result({"ok": False, "code": outcome.code, "detail": outcome.detail}, args.json, args.json_out)
        return 1
    _write_file_preserving_meta(fp, outcome.content, has_bom, eol)
    _emit_result({"ok": True, "code": "OK", "detail": outcome.detail}, args.json, args.json_out)
    return 0


def _comment_probe_for_ext(ext: str, tag: str) -> str:
    if ext == ".py":
        return f"# {tag}"
    if ext in (".svelte", ".vue"):
        return f"<!-- {tag} -->"
    return f"// {tag}"


def run_replay_repo(repo_dir: Path) -> Tuple[int, Dict[str, Any]]:
    raw_abs = Path(os.path.abspath(str(repo_dir)))
    if _is_link_or_junction(raw_abs):
        return 2, {"ok": False, "code": "E_PATH_ESCAPE", "detail": f"root symlink/junction not allowed: {repo_dir.name}"}
    if not repo_dir.is_dir():
        return 2, {"ok": False, "code": "E_DIR_NOT_FOUND", "detail": f"directory not found: {repo_dir}"}
    root_real = repo_dir.resolve()
    candidates: List[Path] = []
    for cur_root, dirnames, filenames in os.walk(repo_dir, topdown=True, followlinks=False):
        cur_p = Path(cur_root)
        kept_dirs: List[str] = []
        for d in sorted(dirnames):
            if d in REPLAY_SKIP_DIRS:
                continue
            dp = cur_p / d
            if _is_link_or_junction(dp):
                try:
                    dp.resolve().relative_to(root_real)
                except ValueError:
                    return 2, {"ok": False, "code": "E_PATH_ESCAPE", "detail": f"symlink/junction {dp} escapes {repo_dir}"}
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fn in sorted(filenames):
            fp = cur_p / fn
            if _is_link_or_junction(fp):
                try:
                    fp.resolve().relative_to(root_real)
                except ValueError:
                    return 2, {"ok": False, "code": "E_PATH_ESCAPE", "detail": f"symlink {fp} escapes {repo_dir}"}
                continue
            if fp.suffix.lower() in REPLAY_EXTS:
                candidates.append(fp)

    files_tested = 0
    repeated_files = 0
    hl_silent = 0
    hl_stale_caught = 0
    hl_atomic_ok = 0
    ln_silent = 0
    sr_first_corrupt = 0

    for fp in candidates[:40]:
        try:
            norm_text, _, _ = _read_file_preserving_meta(fp)
        except (OSError, UnicodeDecodeError):
            continue
        lines = norm_text.splitlines()
        if len(lines) < 6:
            continue
        files_tested += 1

        # 1. Upstream 2-line shift test
        ext_low = fp.suffix.lower()
        sess = HashlineSession()
        _, ancs = sess.serve(norm_text)
        t_idx = min(2, len(lines) - 1)
        mut_line = lines[t_idx] + "  " + _comment_probe_for_ext(ext_low, "r377_probe")
        c_s1 = _comment_probe_for_ext(ext_low, "r377_shift_1")
        c_s2 = _comment_probe_for_ext(ext_low, "r377_shift_2")
        shifted = f"{c_s1}\n{c_s2}\n" + norm_text
        expected_shifted_lines = shifted.splitlines()
        expected_shifted_lines[t_idx + 2] = mut_line
        expected_shifted = "\n".join(expected_shifted_lines) + ("\n" if shifted.endswith("\n") else "")

        res_ln = apply_line_number_patch(shifted, [(t_idx + 1, t_idx + 1, [mut_line])])
        if res_ln.ok and res_ln.content != expected_shifted:
            ln_silent += 1
        res_hl_shift = sess.apply_batch(shifted, [(ancs[t_idx], ancs[t_idx], [mut_line])])
        if res_hl_shift.ok:
            hl_silent += 1
        elif res_hl_shift.code == "E_STALE_ANCHOR":
            hl_stale_caught += 1

        # 2. Disjoint 2-hunk expansion + stateless token verification
        st_toks = HashlineSession.stateless_tokens_for_text(norm_text)
        sess_st = HashlineSession()
        for tok in (st_toks[1], st_toks[-1]):
            a_p, c_p = tok.split(".", 1)
            idx_d = HashlineSession.decode_anchor_index(a_p)
            if idx_d is not None:
                sess_st._served[tok] = (idx_d, c_p)
        h1 = [lines[1], _comment_probe_for_ext(ext_low, "r377_expand_a"), _comment_probe_for_ext(ext_low, "r377_expand_b")]
        h2 = [lines[-1] + "  " + _comment_probe_for_ext(ext_low, "r377_tail")]
        exp_lines = list(lines)
        exp_lines[-1:] = h2
        exp_lines[1:2] = h1
        exp_multi = "\n".join(exp_lines) + ("\n" if norm_text.endswith("\n") else "")
        res_hl_multi = sess_st.apply_batch(norm_text, [(st_toks[1], st_toks[1], h1), (st_toks[-1], st_toks[-1], h2)])
        if res_hl_multi.ok and res_hl_multi.content == exp_multi:
            hl_atomic_ok += 1
        else:
            hl_silent += 1

        # 3. Repeated identical boilerplate detection
        counts: Dict[str, List[int]] = {}
        for idx_l, ln in enumerate(lines):
            if len(ln.strip()) >= 8:
                counts.setdefault(ln, []).append(idx_l)
        dup_candidates = [idxs for idxs in counts.values() if len(idxs) >= 2]
        if dup_candidates:
            repeated_files += 1
            dup_idxs = dup_candidates[0]
            second_idx = dup_idxs[1]
            old_l = lines[second_idx]
            new_l = old_l + "  # r377_second"
            exp_dup_lines = list(lines)
            exp_dup_lines[second_idx] = new_l
            exp_dup = "\n".join(exp_dup_lines) + ("\n" if norm_text.endswith("\n") else "")
            r_sr1 = apply_str_replace(norm_text, old_l, new_l, allow_first_match=True)
            if r_sr1.ok and r_sr1.content != exp_dup:
                sr_first_corrupt += 1
            sess_dup = HashlineSession()
            _, dup_ancs = sess_dup.serve(norm_text)
            r_hl_dup = sess_dup.apply_batch(norm_text, [(dup_ancs[second_idx], dup_ancs[second_idx], [new_l])])
            if not (r_hl_dup.ok and r_hl_dup.content == exp_dup):
                hl_silent += 1

    if files_tested == 0:
        return 2, {"ok": False, "code": "E_NO_SOURCE_FILES", "detail": f"no eligible source files in {repo_dir}"}

    return 0, {
        "ok": hl_silent == 0,
        "code": "OK" if hl_silent == 0 else "E_CORRUPTION",
        "repo": repo_dir.name,
        "files_tested": files_tested,
        "repeated_boilerplate_files": repeated_files,
        "hashline_silent_corruptions": hl_silent,
        "hashline_stale_caught": hl_stale_caught,
        "hashline_atomic_ok": hl_atomic_ok,
        "line_number_silent_corruptions": ln_silent,
        "str_replace_first_corruptions": sr_first_corrupt,
    }


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if not raw_argv:
        sys.stderr.write("error: specify --selftest, --run-bench, --replay-repo, or subcommand (serve|apply-hashline|apply-str-replace)\n")
        return 2

    subcommands = {"serve", "apply-hashline", "apply-str-replace", "replay-repo"}
    lead_json = False
    lead_json_out = ""
    cleaned_argv: List[str] = []
    idx_a = 0
    found_sub: Optional[str] = None
    while idx_a < len(raw_argv):
        tok = raw_argv[idx_a]
        if found_sub is None and tok in subcommands:
            found_sub = tok
            cleaned_argv.append(tok)
            idx_a += 1
            continue
        if found_sub is None and tok == "--json":
            lead_json = True
            idx_a += 1
            continue
        if found_sub is None and tok == "--json-out" and idx_a + 1 < len(raw_argv):
            lead_json_out = raw_argv[idx_a + 1]
            idx_a += 2
            continue
        if found_sub is None and tok.startswith("--json-out="):
            lead_json_out = tok.split("=", 1)[1]
            idx_a += 1
            continue
        cleaned_argv.append(tok)
        idx_a += 1

    if found_sub is not None:
        sub_parser = argparse.ArgumentParser(prog="bench_edit_formats.py")
        sub = sub_parser.add_subparsers(dest="subcmd", required=True)

        p_srv = sub.add_parser("serve", help="Mint line anchors and checksums for a real file.")
        p_srv.add_argument("file", help="Target file path.")
        p_srv.add_argument("--start-line", type=int, default=None, help="1-based start line (inclusive).")
        p_srv.add_argument("--end-line", type=int, default=None, help="1-based end line (inclusive).")
        p_srv.add_argument("--session", type=str, default="", help="Optional session JSON file path.")
        p_srv.add_argument("--repo-root", type=str, default="", help="Optional workspace root for symlink/junction containment.")
        p_srv.add_argument("--json", action="store_true", help="Emit JSON output.")
        p_srv.add_argument("--json-out", type=str, default="", help="Optional path to write JSON report.")

        p_hl = sub.add_parser("apply-hashline", help="Atomically apply hashline anchor edits to a real file.")
        p_hl.add_argument("file", help="Target file path.")
        p_hl.add_argument("--session", type=str, default="", help="Optional session JSON file path (omit when using stateless <anc>.<cs8> tokens).")
        p_hl.add_argument("--edits-json", type=str, required=True, help="JSON list of {from, to, lines[]}.")
        p_hl.add_argument("--repo-root", type=str, default="", help="Optional workspace root for symlink/junction containment.")
        p_hl.add_argument("--json", action="store_true", help="Emit JSON output.")
        p_hl.add_argument("--json-out", type=str, default="", help="Optional path to write JSON report.")

        p_sr = sub.add_parser("apply-str-replace", help="Apply substring replacement to a real file.")
        p_sr.add_argument("file", help="Target file path.")
        p_sr.add_argument("--old", type=str, required=True, help="Exact substring to find.")
        p_sr.add_argument("--new", type=str, required=True, help="Replacement string.")
        p_sr.add_argument("--strict", action="store_true", help="Fail closed with E_AMBIGUOUS_MATCH if old matches >1 time.")
        p_sr.add_argument("--repo-root", type=str, default="", help="Optional workspace root for symlink/junction containment.")
        p_sr.add_argument("--json", action="store_true", help="Emit JSON output.")
        p_sr.add_argument("--json-out", type=str, default="", help="Optional path to write JSON report.")

        p_rr = sub.add_parser("replay-repo", help="Run non-destructive edit-format replay across a real repository.")
        p_rr.add_argument("repo_dir", help="Target repository or component directory.")
        p_rr.add_argument("--json", action="store_true", help="Emit JSON output.")
        p_rr.add_argument("--json-out", type=str, default="", help="Optional path to write JSON report.")

        s_args = sub_parser.parse_args(cleaned_argv)
        s_args.json = bool(s_args.json or lead_json)
        s_args.json_out = s_args.json_out or lead_json_out
        if s_args.subcmd == "serve":
            return _cmd_serve(s_args)
        if s_args.subcmd == "apply-hashline":
            return _cmd_apply_hashline(s_args)
        if s_args.subcmd == "replay-repo":
            rc, rep = run_replay_repo(Path(s_args.repo_dir))
            _emit_result(rep, True, s_args.json_out)
            return rc
        return _cmd_apply_str_replace(s_args)

    parser = argparse.ArgumentParser(
        description="Offline Coding-Agent Edit Format Reliability Benchmark & Real-File Hashline CLI (pure stdlib)."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 28 deterministic self-tests.")
    parser.add_argument("--run-bench", action="store_true", help="Print full 6-scenario edit format matrix.")
    parser.add_argument("--replay-repo", type=str, default="", help="Run non-destructive edit-format replay across a real repository.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    parser.add_argument("--json-out", type=str, default="", help="Optional path to write JSON report.")
    args = parser.parse_args(raw_argv)

    if args.selftest:
        report = run_selftest()
        if args.json_out:
            out = Path(args.json_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(f"SELFTEST {report['passed']}/{report['total']} passed")
            for item in report["tests"]:
                status = "PASS" if item["passed"] else "FAIL"
                print(f"  [{status}] {item['name']}: {item['detail']}")
        return 0 if report["all_passed"] else 1

    if args.replay_repo:
        rc, rep = run_replay_repo(Path(args.replay_repo))
        _emit_result(rep, True if args.json else True, args.json_out)
        return rc

    if args.run_bench:
        bench = run_benchmark()
        if args.json_out:
            out = Path(args.json_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(bench, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(bench, indent=2, ensure_ascii=False))
        else:
            print("EDIT FORMAT RELIABILITY MATRIX")
            for row in bench["scenarios"]:
                print(f"  {row['scenario']}: {json.dumps(row, ensure_ascii=False)}")
        return 0

    sys.stderr.write("error: specify --selftest, --run-bench, --replay-repo, or subcommand\n")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
