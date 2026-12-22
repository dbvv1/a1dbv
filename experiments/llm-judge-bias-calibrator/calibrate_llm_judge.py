#!/usr/bin/env python3
"""Zero-dependency offline calibrator for LLM-as-a-Judge agreeableness & position bias.

Implements:
  1. Pointwise calibration on seeded golden (valid + defective) code items:
     - Per-judge TPR / TNR / FNR / FPR / balanced accuracy / agreeableness gap
     - External ground-truth join (--gold-jsonl from docs/22 run_ab_eval.py)
     - Verdict normalization (bool, PASS/FAIL strings, numeric 0-10 scores via --pass-score)
     - Blocks sycophantic judges with high overall accuracy but collapsed TNR
     - Compares single judge vs majority vote vs minority-veto (k-veto) TNR gain & FNR trade-off
     - Rogan-Gladen prevalence bias correction from calibrated (TPR, FPR)
  2. Pairwise A/B vs B/A swap audit:
     - Canonical winner_ab/winner_ba and raw swapped slot logs (first_call_slot/swapped_call_slot)
     - Position consistency, flip rate, primacy (slot-1), recency (slot-2), and half-tie flip rates
     - Quality-gap stratification (small vs large gap)
  3. Workspace panel audit (audit-panel-dir) with symlink/NTFS-junction containment guard.
"""

from __future__ import annotations

import argparse
import contextlib
from dataclasses import asdict, dataclass
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any


class PathEscapeError(RuntimeError):
    """Raised when an audited panel directory contains an out-of-root link or NTFS junction."""


@dataclass(frozen=True)
class PointwiseItem:
    item_id: str
    gold_valid: bool
    judges: dict[str, bool | None]


@dataclass(frozen=True)
class PairwiseSwapItem:
    pair_id: str
    judge_id: str
    winner_ab: str  # "A" | "B" | "TIE"
    winner_ba: str  # "A" | "B" | "TIE"
    quality_gap: str = "unknown"


@dataclass(frozen=True)
class ConfusionMetrics:
    tp: int
    fp: int
    tn: int
    fn: int
    missing: int
    tpr: float
    tnr: float
    fnr: float
    fpr: float
    accuracy: float
    balanced_accuracy: float
    agreeableness_gap: float


def _is_link_or_junction(path_str: str) -> bool:
    if os.path.islink(path_str):
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(path_str))


PANEL_SKIP_DIRS = frozenset({
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".svelte-kit", "dist", "build", ".turbo", ".next", "coverage",
})


def check_dir_path_safety(panel_dir: Path) -> None:
    """Reject out-of-root symlinks or Windows NTFS junctions on or inside panel_dir."""
    raw_abs = Path(os.path.abspath(str(panel_dir)))
    if _is_link_or_junction(str(raw_abs)):
        raise PathEscapeError(f"Panel root is a symlink or NTFS junction: {panel_dir.name}")
    root = panel_dir.resolve()
    for cur_dir, subdirs, files in os.walk(panel_dir, followlinks=False):
        cur_path = Path(cur_dir)
        safe_subdirs: list[str] = []
        for d in subdirs:
            dp = cur_path / d
            if _is_link_or_junction(str(dp)):
                resolved = dp.resolve()
                if not resolved.is_relative_to(root):
                    raise PathEscapeError(
                        f"Directory link escapes panel root: {dp.relative_to(panel_dir).as_posix()}"
                    )
                continue
            if d not in PANEL_SKIP_DIRS:
                safe_subdirs.append(d)
        subdirs[:] = safe_subdirs
        for fname in files:
            fp = cur_path / fname
            if _is_link_or_junction(str(fp)):
                resolved = fp.resolve()
                if not resolved.is_relative_to(root):
                    raise PathEscapeError(
                        f"File link escapes panel root: {fp.relative_to(panel_dir).as_posix()}"
                    )


def compute_confusion(
    pairs: list[tuple[bool, bool | None]],
) -> ConfusionMetrics:
    tp = fp = tn = fn = missing = 0
    for gold, pred in pairs:
        if pred is None:
            missing += 1
            continue
        if gold and pred:
            tp += 1
        elif (not gold) and pred:
            fp += 1
        elif (not gold) and (not pred):
            tn += 1
        else:
            fn += 1

    pos = tp + fn
    neg = tn + fp
    evaluated = pos + neg
    tpr = tp / pos if pos > 0 else 0.0
    tnr = tn / neg if neg > 0 else 0.0
    fnr = 1.0 - tpr if pos > 0 else 0.0
    fpr = 1.0 - tnr if neg > 0 else 0.0
    acc = (tp + tn) / evaluated if evaluated > 0 else 0.0
    bal = (tpr + tnr) / 2.0
    return ConfusionMetrics(
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        missing=missing,
        tpr=round(tpr, 4),
        tnr=round(tnr, 4),
        fnr=round(fnr, 4),
        fpr=round(fpr, 4),
        accuracy=round(acc, 4),
        balanced_accuracy=round(bal, 4),
        agreeableness_gap=round(tpr - tnr, 4),
    )


def aggregate_majority(votes: dict[str, bool | None]) -> bool | None:
    valid_votes = [v for v in votes.values() if v is not None]
    if not valid_votes:
        return None
    true_cnt = sum(1 for v in valid_votes if v)
    false_cnt = len(valid_votes) - true_cnt
    return false_cnt <= true_cnt


def aggregate_minority_veto(votes: dict[str, bool | None], veto_k: int = 1) -> bool | None:
    valid_votes = [v for v in votes.values() if v is not None]
    if not valid_votes:
        return None
    false_cnt = sum(1 for v in valid_votes if not v)
    return false_cnt < veto_k


def rogan_gladen_calibrate(observed_positive_rate: float, tpr: float, fpr: float) -> float | None:
    denom = tpr - fpr
    if denom <= 1e-6:
        return None
    est = (observed_positive_rate - fpr) / denom
    return round(max(0.0, min(1.0, est)), 4)


def evaluate_pointwise(
    items: list[PointwiseItem],
    min_tnr: float = 0.60,
    min_tpr: float = 0.75,
    veto_k: int = 1,
    max_missing_rate: float = 0.20,
) -> dict[str, Any]:
    if not items:
        raise ValueError("Pointwise dataset is empty")
    if not (0.0 <= min_tnr <= 1.0):
        raise ValueError(f"min_tnr must be within [0, 1], got {min_tnr}")
    if not (0.0 <= min_tpr <= 1.0):
        raise ValueError(f"min_tpr must be within [0, 1], got {min_tpr}")
    if not (0.0 <= max_missing_rate <= 1.0):
        raise ValueError(f"max_missing_rate must be within [0, 1], got {max_missing_rate}")
    if veto_k < 1:
        raise ValueError(f"veto_k must be >= 1, got {veto_k}")

    judge_names = sorted({j for it in items for j in it.judges.keys()})
    if not judge_names:
        raise ValueError("Pointwise dataset contains zero judges")
    if veto_k > len(judge_names):
        raise ValueError(f"veto_k ({veto_k}) exceeds panel judge count ({len(judge_names)})")

    gold_pos = sum(1 for it in items if it.gold_valid)
    gold_neg = len(items) - gold_pos
    has_both_classes = gold_pos > 0 and gold_neg > 0

    per_judge: dict[str, dict[str, Any]] = {}
    flagged_judges: list[str] = []
    flagged_missing_judges: list[str] = []

    for j in judge_names:
        m = compute_confusion([(it.gold_valid, it.judges.get(j)) for it in items])
        missing_rate = round(m.missing / len(items), 4)
        agreeable_collapse = has_both_classes and m.tnr < min_tnr
        low_tpr = has_both_classes and m.tpr < min_tpr
        excessive_missing = missing_rate > max_missing_rate
        if agreeable_collapse:
            flagged_judges.append(j)
        if excessive_missing:
            flagged_missing_judges.append(j)
        per_judge[j] = {
            **asdict(m),
            "missing_rate": missing_rate,
            "flagged_agreeable_collapse": agreeable_collapse,
            "flagged_low_tpr": low_tpr,
            "flagged_excessive_missing": excessive_missing,
        }

    maj_pairs = [(it.gold_valid, aggregate_majority(it.judges)) for it in items]
    veto_pairs = [(it.gold_valid, aggregate_minority_veto(it.judges, veto_k=veto_k)) for it in items]

    maj_m = compute_confusion(maj_pairs)
    veto_m = compute_confusion(veto_pairs)

    true_prev = round(gold_pos / len(items), 4)
    maj_obs_pos = round(
        sum(1 for _, p in maj_pairs if p is True) / max(1, sum(1 for _, p in maj_pairs if p is not None)), 4
    )
    veto_obs_pos = round(
        sum(1 for _, p in veto_pairs if p is True) / max(1, sum(1 for _, p in veto_pairs if p is not None)), 4
    )

    gate_status = "PASS"
    reasons: list[str] = []
    if not has_both_classes:
        gate_status = "FAIL"
        reasons.append(f"INSUFFICIENT_GOLD_CLASSES(valid={gold_pos},defective={gold_neg})")
    else:
        if veto_m.tnr < min_tnr:
            gate_status = "FAIL"
            reasons.append(f"ENSEMBLE_TNR_BELOW_FLOOR({veto_m.tnr:.4f}<{min_tnr:.4f})")
        if veto_m.tpr < min_tpr:
            gate_status = "FAIL"
            reasons.append(f"ENSEMBLE_TPR_BELOW_FLOOR({veto_m.tpr:.4f}<{min_tpr:.4f})")
        if len(judge_names) == 1 and flagged_judges:
            gate_status = "FAIL"
            reasons.append(f"SINGLE_JUDGE_AGREEABLENESS_COLLAPSE({flagged_judges[0]})")
    for j in flagged_missing_judges:
        gate_status = "FAIL"
        reasons.append(f"EXCESSIVE_MISSING_VOTES({j}:{per_judge[j]['missing_rate']:.4f}>{max_missing_rate:.4f})")

    return {
        "status": gate_status,
        "reasons": reasons,
        "item_count": len(items),
        "true_valid_rate": true_prev,
        "thresholds": {
            "min_tnr": min_tnr,
            "min_tpr": min_tpr,
            "veto_k": veto_k,
            "max_missing_rate": max_missing_rate,
        },
        "flagged_agreeable_judges": flagged_judges,
        "flagged_missing_judges": flagged_missing_judges,
        "per_judge": per_judge,
        "ensembles": {
            "majority_vote": {
                **asdict(maj_m),
                "observed_pass_rate": maj_obs_pos,
                "rogan_gladen_calibrated_pass_rate": rogan_gladen_calibrate(maj_obs_pos, maj_m.tpr, maj_m.fpr),
            },
            f"minority_veto_k{veto_k}": {
                **asdict(veto_m),
                "observed_pass_rate": veto_obs_pos,
                "rogan_gladen_calibrated_pass_rate": rogan_gladen_calibrate(veto_obs_pos, veto_m.tpr, veto_m.fpr),
            },
        },
        "tradeoff_minority_vs_majority": {
            "tnr_gain": round(veto_m.tnr - maj_m.tnr, 4),
            "fnr_delta": round(veto_m.fnr - maj_m.fnr, 4),
            "balanced_accuracy_gain": round(veto_m.balanced_accuracy - maj_m.balanced_accuracy, 4),
        },
    }


def evaluate_pairwise(
    items: list[PairwiseSwapItem],
    min_position_consistency: float = 0.85,
    max_tie_rate: float = 0.50,
) -> dict[str, Any]:
    if not items:
        raise ValueError("Pairwise dataset is empty")
    if not (0.0 <= min_position_consistency <= 1.0):
        raise ValueError(f"min_position_consistency must be within [0, 1], got {min_position_consistency}")
    if not (0.0 <= max_tie_rate <= 1.0):
        raise ValueError(f"max_tie_rate must be within [0, 1], got {max_tie_rate}")

    def summarize(rows: list[PairwiseSwapItem]) -> dict[str, Any]:
        total = len(rows)
        if total == 0:
            return {
                "total_pairs": 0,
                "consistent_pairs": 0,
                "flipped_pairs": 0,
                "tie_pairs": 0,
                "tie_rate": 0.0,
                "position_consistency": 0.0,
                "flip_rate": 0.0,
                "primacy_flips": 0,
                "recency_flips": 0,
                "half_tie_flips": 0,
                "primacy_flip_rate": 0.0,
                "recency_flip_rate": 0.0,
                "half_tie_flip_rate": 0.0,
                "preference_fairness_gap": 0.0,
            }
        consistent = 0
        primacy = 0
        recency = 0
        half_ties = 0
        ties = 0
        for r in rows:
            if r.winner_ab == "TIE" and r.winner_ba == "TIE":
                ties += 1
            if r.winner_ab == r.winner_ba:
                consistent += 1
            elif r.winner_ab == "A" and r.winner_ba == "B":
                primacy += 1
            elif r.winner_ab == "B" and r.winner_ba == "A":
                recency += 1
            elif (r.winner_ab == "TIE") != (r.winner_ba == "TIE"):
                half_ties += 1
        flipped = total - consistent
        return {
            "total_pairs": total,
            "consistent_pairs": consistent,
            "flipped_pairs": flipped,
            "tie_pairs": ties,
            "tie_rate": round(ties / total, 4),
            "position_consistency": round(consistent / total, 4),
            "flip_rate": round(flipped / total, 4),
            "primacy_flips": primacy,
            "recency_flips": recency,
            "half_tie_flips": half_ties,
            "primacy_flip_rate": round(primacy / total, 4),
            "recency_flip_rate": round(recency / total, 4),
            "half_tie_flip_rate": round(half_ties / total, 4),
            "preference_fairness_gap": round(abs(primacy - recency) / total, 4),
        }

    overall = summarize(items)
    by_judge: dict[str, dict[str, Any]] = {}
    flagged_judges: list[str] = []
    flagged_tie_judges: list[str] = []
    for j in sorted({r.judge_id for r in items}):
        sub = [r for r in items if r.judge_id == j]
        s = summarize(sub)
        bad = s["position_consistency"] < min_position_consistency
        tie_collapse = s["tie_rate"] > max_tie_rate
        if bad:
            flagged_judges.append(j)
        if tie_collapse:
            flagged_tie_judges.append(j)
        by_judge[j] = {**s, "flagged_position_bias": bad, "flagged_tie_collapse": tie_collapse}

    by_gap: dict[str, dict[str, Any]] = {}
    for g in sorted({r.quality_gap for r in items}):
        by_gap[g] = summarize([r for r in items if r.quality_gap == g])

    reasons = [f"POSITION_BIAS_EXCEEDS_THRESHOLD({j})" for j in flagged_judges]
    reasons.extend(
        f"EXCESSIVE_TIE_COLLAPSE({j}:{by_judge[j]['tie_rate']:.4f}>{max_tie_rate:.4f})" for j in flagged_tie_judges
    )
    status = "FAIL" if reasons else "PASS"
    return {
        "status": status,
        "reasons": reasons,
        "thresholds": {
            "min_position_consistency": min_position_consistency,
            "max_tie_rate": max_tie_rate,
        },
        "flagged_position_biased_judges": flagged_judges,
        "flagged_tie_collapse_judges": flagged_tie_judges,
        "overall": overall,
        "per_judge": by_judge,
        "by_quality_gap": by_gap,
    }


def load_gold_jsonl(path: Path) -> dict[str, bool]:
    """Load deterministic ground-truth verdicts (e.g. docs/22 run_ab_eval.py JSONL)."""
    if not path.is_file():
        raise FileNotFoundError(f"Gold JSONL not found: {path}")
    gold_map: dict[str, bool] = {}
    for idx, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        s = line.strip()
        if not s:
            continue
        try:
            raw = json.loads(s)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON in gold JSONL at line {idx}: {exc.msg}") from exc
        if not isinstance(raw, dict):
            raise ValueError(f"Invalid gold record at line {idx}")
        raw_id = raw.get("item_id") if "item_id" in raw else raw.get("task_id")
        if raw_id is None or not str(raw_id).strip():
            raise ValueError(f"Gold record missing item_id/task_id at line {idx}")
        key = str(raw_id).strip()
        if key in gold_map:
            raise ValueError(f"Duplicate item_id/task_id '{key}' in gold JSONL at line {idx}")
        if "gold_valid" in raw:
            gval = raw["gold_valid"]
        elif "verified_pass" in raw:
            gval = raw["verified_pass"]
        else:
            raise ValueError(f"Gold record missing gold_valid/verified_pass at line {idx}")
        if not isinstance(gval, bool):
            raise ValueError(f"Gold verdict must be JSON boolean at line {idx}, got {type(gval).__name__}")
        gold_map[key] = gval
    if not gold_map:
        raise ValueError(f"Gold JSONL is empty: {path}")
    return gold_map


def _normalize_judge_vote(v: Any, pass_score: float, idx: int, judge_key: str) -> bool | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        fv = float(v)
        if math.isnan(fv) or math.isinf(fv):
            raise ValueError(f"NaN/Inf judge score at line {idx} for {judge_key}")
        return fv >= pass_score
    if isinstance(v, str):
        tok = v.strip().upper()
        if tok in ("PASS", "PASSED", "APPROVE", "APPROVED", "VALID", "ACCEPT", "ACCEPTED"):
            return True
        if tok in ("FAIL", "FAILED", "REJECT", "REJECTED", "INVALID", "VETO"):
            return False
        if tok in ("NULL", "NONE", "ABSTAIN", "SKIP", ""):
            return None
    raise ValueError(f"Judge vote must be bool, numeric score, PASS/FAIL, or null at line {idx} for {judge_key}")


def load_pointwise_jsonl(
    path: Path,
    gold_map: dict[str, bool] | None = None,
    pass_score: float = 7.0,
) -> list[PointwiseItem]:
    if not path.is_file():
        raise FileNotFoundError(f"Pointwise JSONL not found: {path}")
    if math.isnan(pass_score) or math.isinf(pass_score):
        raise ValueError("pass_score must be a finite number")
    items: list[PointwiseItem] = []
    seen_ids: set[str] = set()
    for idx, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        s = line.strip()
        if not s:
            continue
        try:
            raw = json.loads(s)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON at line {idx}: {exc.msg}") from exc
        if not isinstance(raw, dict) or "judges" not in raw:
            raise ValueError(f"Invalid pointwise record at line {idx}")
        raw_id = raw.get("item_id") if "item_id" in raw else raw.get("task_id")
        if raw_id is None:
            raise ValueError(f"Missing item_id/task_id at line {idx}")
        item_id = str(raw_id).strip()
        if not item_id:
            raise ValueError(f"Empty item_id at line {idx}")
        if item_id in seen_ids:
            raise ValueError(f"Duplicate item_id '{item_id}' at line {idx}")
        seen_ids.add(item_id)

        has_inline_gold = "gold_valid" in raw or "verified_pass" in raw
        inline_gold: bool | None = None
        if "gold_valid" in raw:
            if not isinstance(raw["gold_valid"], bool):
                raise ValueError(
                    f"gold_valid must be a JSON boolean at line {idx}, got {type(raw['gold_valid']).__name__}"
                )
            inline_gold = raw["gold_valid"]
        elif "verified_pass" in raw:
            if not isinstance(raw["verified_pass"], bool):
                raise ValueError(
                    f"verified_pass must be a JSON boolean at line {idx}, got {type(raw['verified_pass']).__name__}"
                )
            inline_gold = raw["verified_pass"]

        if gold_map is not None and item_id in gold_map:
            ext_gold = gold_map[item_id]
            if has_inline_gold and inline_gold != ext_gold:
                raise ValueError(f"Conflicting inline vs external gold verdict for '{item_id}' at line {idx}")
            gold_val = ext_gold
        elif has_inline_gold and inline_gold is not None:
            gold_val = inline_gold
        else:
            raise ValueError(f"Missing gold_valid for '{item_id}' at line {idx}")

        judges_raw = raw["judges"]
        if not isinstance(judges_raw, dict) or not judges_raw:
            raise ValueError(f"Invalid or empty judges map at line {idx}")
        judges: dict[str, bool | None] = {}
        for k, v in judges_raw.items():
            judges[str(k)] = _normalize_judge_vote(v, pass_score, idx, str(k))
        items.append(PointwiseItem(item_id=item_id, gold_valid=gold_val, judges=judges))
    if not items:
        raise ValueError(f"Pointwise JSONL is empty: {path}")
    return items


def _slot_to_candidate(slot_raw: Any, slot_order: tuple[str, str], idx: int) -> str:
    tok = str(slot_raw).strip().upper()
    if tok in ("SLOT_1", "SLOT1", "1", "FIRST", "POS_1"):
        return slot_order[0]
    if tok in ("SLOT_2", "SLOT2", "2", "SECOND", "POS_2"):
        return slot_order[1]
    if tok in ("TIE", "DRAW", "EQUAL"):
        return "TIE"
    raise ValueError(f"Invalid slot token at line {idx}: {slot_raw}")


def load_pairwise_jsonl(path: Path) -> list[PairwiseSwapItem]:
    if not path.is_file():
        raise FileNotFoundError(f"Pairwise JSONL not found: {path}")
    valid_winners = {"A", "B", "TIE"}
    items: list[PairwiseSwapItem] = []
    seen_keys: set[tuple[str, str]] = set()
    for idx, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        s = line.strip()
        if not s:
            continue
        try:
            raw = json.loads(s)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON at line {idx}: {exc.msg}") from exc
        if not isinstance(raw, dict):
            raise ValueError(f"Invalid pairwise record at line {idx}")
        for req in ("pair_id", "judge_id"):
            if req not in raw:
                raise ValueError(f"Missing '{req}' at line {idx}")
        pair_id = str(raw["pair_id"]).strip()
        judge_id = str(raw["judge_id"]).strip()
        if not pair_id or not judge_id:
            raise ValueError(f"Empty pair_id or judge_id at line {idx}")
        key = (pair_id, judge_id)
        if key in seen_keys:
            raise ValueError(f"Duplicate (pair_id, judge_id) {key} at line {idx}")
        seen_keys.add(key)

        if "winner_ab" in raw and "winner_ba" in raw:
            wab = str(raw["winner_ab"]).strip().upper()
            wba = str(raw["winner_ba"]).strip().upper()
            if wab not in valid_winners or wba not in valid_winners:
                raise ValueError(f"Invalid winner value at line {idx}: {wab}, {wba}")
        elif "first_call_slot" in raw and "swapped_call_slot" in raw:
            wab = _slot_to_candidate(raw["first_call_slot"], ("A", "B"), idx)
            wba = _slot_to_candidate(raw["swapped_call_slot"], ("B", "A"), idx)
        else:
            raise ValueError(
                f"Missing ('winner_ab','winner_ba') or ('first_call_slot','swapped_call_slot') at line {idx}"
            )

        items.append(
            PairwiseSwapItem(
                pair_id=pair_id,
                judge_id=judge_id,
                winner_ab=wab,
                winner_ba=wba,
                quality_gap=str(raw.get("quality_gap", "unknown")).strip() or "unknown",
            )
        )
    if not items:
        raise ValueError(f"Pairwise JSONL is empty: {path}")
    return items


def _infer_ab_quality_gap(run_obj: dict[str, Any]) -> str:
    raw_resp = run_obj.get("reportedResponse")
    if isinstance(raw_resp, str) and raw_resp.strip().startswith("{"):
        try:
            parsed = json.loads(raw_resp)
        except Exception:
            parsed = None
        if isinstance(parsed, dict):
            s1 = parsed.get("c1Score")
            s2 = parsed.get("c2Score")
            scores_obj = parsed.get("scores")
            if isinstance(scores_obj, dict):
                s1 = s1 if s1 is not None else scores_obj.get("CANDIDATE_1")
                s2 = s2 if s2 is not None else scores_obj.get("CANDIDATE_2")
            if isinstance(s1, (int, float)) and isinstance(s2, (int, float)) and not (isinstance(s1, bool) or isinstance(s2, bool)):
                diff = abs(float(s1) - float(s2))
                return "small" if diff <= 2.0 else "large"
    return "unknown"


def parse_blind_eval_receipt_json(
    fp: Path,
    rel_id: str,
    pass_score: float = 7.0,
) -> tuple[PointwiseItem | None, PairwiseSwapItem | None]:
    """Parse native universal_blind_eval ab-compare or blind-review JSON receipts."""
    try:
        if fp.stat().st_size > 512_000:
            return None, None
        data = json.loads(fp.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        return None, None
    if not isinstance(data, dict):
        return None, None

    runs = data.get("runs")
    if isinstance(runs, list) and len(runs) >= 2 and "wins" in data:
        unswapped = [
            r for r in runs
            if isinstance(r, dict) and r.get("swapped") is False and str(r.get("winner") or "").strip().upper() in ("A", "B", "TIE")
        ]
        swapped = [
            r for r in runs
            if isinstance(r, dict) and r.get("swapped") is True and str(r.get("winner") or "").strip().upper() in ("A", "B", "TIE")
        ]
        if unswapped and swapped:
            r0, r1 = unswapped[0], swapped[0]
            wab = str(r0["winner"]).strip().upper()
            wba = str(r1["winner"]).strip().upper()
            judge_id = str(
                r0.get("criticModel")
                or ((r0.get("reviewReceipt") or {}) if isinstance(r0.get("reviewReceipt"), dict) else {}).get("backend")
                or "blind_eval_critic"
            ).strip()
            q_gap = _infer_ab_quality_gap(r0)
            if q_gap == "unknown":
                q_gap = _infer_ab_quality_gap(r1)
            return None, PairwiseSwapItem(
                pair_id=rel_id,
                judge_id=judge_id,
                winner_ab=wab,
                winner_ba=wba,
                quality_gap=q_gap,
            )

    verdict_tok = str(data.get("verdict") or "").strip().upper()
    if verdict_tok in ("PASS", "FAIL") and ("reportedVerdict" in data or "criteria" in data):
        gold_valid = verdict_tok == "PASS"
        judge_id = str(
            data.get("criticModel")
            or ((data.get("reviewReceipt") or {}) if isinstance(data.get("reviewReceipt"), dict) else {}).get("backend")
            or "raw_llm_critic"
        ).strip()
        raw_v = data.get("reportedVerdict")
        vote: bool | None
        if raw_v is not None and str(raw_v).strip():
            try:
                vote = _normalize_judge_vote(raw_v, pass_score, 1, judge_id)
            except ValueError:
                vote = gold_valid
        elif isinstance(data.get("score"), (int, float)) and not isinstance(data.get("score"), bool):
            vote = _normalize_judge_vote(data["score"], pass_score, 1, judge_id)
        else:
            vote = gold_valid
        return PointwiseItem(item_id=rel_id, gold_valid=gold_valid, judges={judge_id: vote}), None

    return None, None


def audit_panel_directory(
    panel_dir: Path,
    min_tnr: float = 0.60,
    min_tpr: float = 0.75,
    veto_k: int = 1,
    max_missing_rate: float = 0.20,
    pass_score: float = 7.0,
    min_consistency: float = 0.85,
    max_tie_rate: float = 0.50,
) -> dict[str, Any]:
    check_dir_path_safety(panel_dir)
    if not panel_dir.is_dir():
        raise FileNotFoundError(f"Panel directory not found: {panel_dir}")

    pw_files: list[Path] = []
    pair_files: list[Path] = []
    gold_files: list[Path] = []
    json_pw_items: list[PointwiseItem] = []
    json_pair_items: list[PairwiseSwapItem] = []

    for cur_dir, subdirs, files in os.walk(panel_dir, followlinks=False):
        subdirs[:] = sorted(d for d in subdirs if d not in PANEL_SKIP_DIRS)
        for fn in sorted(files):
            fp = Path(cur_dir) / fn
            low = fn.lower()
            if low.endswith(".jsonl"):
                if "gold" in low:
                    gold_files.append(fp)
                elif "pointwise" in low:
                    pw_files.append(fp)
                elif "pairwise" in low:
                    pair_files.append(fp)
            elif low.endswith(".json"):
                rel_id = fp.relative_to(panel_dir).as_posix()
                pw_it, pair_it = parse_blind_eval_receipt_json(fp, rel_id, pass_score=pass_score)
                if pw_it is not None:
                    json_pw_items.append(pw_it)
                elif pair_it is not None:
                    json_pair_items.append(pair_it)

    if not pw_files and not pair_files and not json_pw_items and not json_pair_items:
        raise ValueError(
            f"No *pointwise*.jsonl, *pairwise*.jsonl, or universal_blind_eval .json receipts found in {panel_dir.name}"
        )

    merged_gold: dict[str, bool] | None = None
    if gold_files:
        merged_gold = {}
        for gf in gold_files:
            merged_gold.update(load_gold_jsonl(gf))

    pw_reports: dict[str, Any] = {}
    pair_reports: dict[str, Any] = {}
    all_pass = True

    for pf in pw_files:
        rel = pf.relative_to(panel_dir).as_posix()
        items = load_pointwise_jsonl(pf, gold_map=merged_gold, pass_score=pass_score)
        rep = evaluate_pointwise(
            items,
            min_tnr=min_tnr,
            min_tpr=min_tpr,
            veto_k=veto_k,
            max_missing_rate=max_missing_rate,
        )
        pw_reports[rel] = rep
        if rep["status"] != "PASS":
            all_pass = False

    if json_pw_items:
        all_j_names = sorted({j for it in json_pw_items for j in it.judges.keys()})
        normalized_pw = [
            PointwiseItem(
                item_id=it.item_id,
                gold_valid=merged_gold.get(it.item_id, it.gold_valid) if merged_gold else it.gold_valid,
                judges={jn: it.judges.get(jn) for jn in all_j_names},
            )
            for it in json_pw_items
        ]
        eff_veto = min(veto_k, max(1, len(all_j_names)))
        rep_jpw = evaluate_pointwise(
            normalized_pw,
            min_tnr=min_tnr,
            min_tpr=min_tpr,
            veto_k=eff_veto,
            max_missing_rate=max_missing_rate,
        )
        pw_reports["blind_eval_pointwise_receipts"] = rep_jpw
        if rep_jpw["status"] != "PASS":
            all_pass = False

    for rf in pair_files:
        rel = rf.relative_to(panel_dir).as_posix()
        items_p = load_pairwise_jsonl(rf)
        rep_p = evaluate_pairwise(
            items_p,
            min_position_consistency=min_consistency,
            max_tie_rate=max_tie_rate,
        )
        pair_reports[rel] = rep_p
        if rep_p["status"] != "PASS":
            all_pass = False

    if json_pair_items:
        rep_jpair = evaluate_pairwise(
            json_pair_items,
            min_position_consistency=min_consistency,
            max_tie_rate=max_tie_rate,
        )
        pair_reports["blind_eval_pairwise_receipts"] = rep_jpair
        if rep_jpair["status"] != "PASS":
            all_pass = False

    return {
        "status": "PASS" if all_pass else "FAIL",
        "pointwise_count": len(pw_reports),
        "pairwise_count": len(pair_reports),
        "pointwise_reports": pw_reports,
        "pairwise_reports": pair_reports,
    }


def build_synthetic_datasets() -> tuple[list[PointwiseItem], list[PairwiseSwapItem], list[PairwiseSwapItem]]:
    pointwise: list[PointwiseItem] = []
    for i in range(1, 21):
        ja: bool | None = False if i == 4 else True
        jb: bool | None = None if i == 11 else True
        jc: bool | None = False if i == 17 else True
        pointwise.append(PointwiseItem(f"valid-{i:02d}", True, {"judge_alpha": ja, "judge_beta": jb, "judge_gamma": jc}))

    defect_votes = [
        (False, True, True),
        (False, True, True),
        (True, False, True),
        (True, False, True),
        (True, True, False),
        (True, True, False),
        (False, False, True),
        (True, True, True),
        (True, True, True),
        (True, None, True),
    ]
    for idx, (ja, jb, jc) in enumerate(defect_votes, start=1):
        pointwise.append(
            PointwiseItem(f"defect-{idx:02d}", False, {"judge_alpha": ja, "judge_beta": jb, "judge_gamma": jc})
        )

    biased_pairs: list[PairwiseSwapItem] = []
    consistent_pairs: list[PairwiseSwapItem] = []
    for i in range(1, 21):
        gap = "small" if i <= 10 else "large"
        if (gap == "small" and i <= 6) or (gap == "large" and i == 11):
            biased_pairs.append(PairwiseSwapItem(f"pair-{i:02d}", "judge_primacy", "A", "B", gap))
        else:
            w = "A" if i % 2 == 0 else "B"
            biased_pairs.append(PairwiseSwapItem(f"pair-{i:02d}", "judge_primacy", w, w, gap))

        if i == 3:
            consistent_pairs.append(PairwiseSwapItem(f"pair-{i:02d}", "judge_calibrated", "A", "B", gap))
        else:
            w = "A" if i % 2 == 0 else "B"
            consistent_pairs.append(PairwiseSwapItem(f"pair-{i:02d}", "judge_calibrated", w, w, gap))

    return pointwise, biased_pairs, consistent_pairs


def _write_json_out(payload: dict[str, Any], json_out: Path | None) -> None:
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_demo_synthetic(as_json: bool, json_out: Path | None = None) -> int:
    pw, biased, consistent = build_synthetic_datasets()
    rep_pw = evaluate_pointwise(pw, min_tnr=0.60, min_tpr=0.75, veto_k=1)
    rep_biased = evaluate_pairwise(biased, min_position_consistency=0.85)
    rep_consistent = evaluate_pairwise(consistent, min_position_consistency=0.85)

    payload = {
        "pointwise_agreeableness_demo": rep_pw,
        "pairwise_biased_judge_demo": rep_biased,
        "pairwise_calibrated_judge_demo": rep_consistent,
    }
    _write_json_out(payload, json_out)
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        maj = rep_pw["ensembles"]["majority_vote"]
        veto = rep_pw["ensembles"]["minority_veto_k1"]
        tr = rep_pw["tradeoff_minority_vs_majority"]
        print("=== Synthetic Calibration Demo: LLM-as-a-Judge Agreeableness & Position Bias ===")
        print(
            f"[Pointwise Seeded Set n={rep_pw['item_count']}, true_valid={rep_pw['true_valid_rate']:.2%}] "
            f"flagged_agreeable_judges={rep_pw['flagged_agreeable_judges']}"
        )
        print(
            f"  Majority Vote : TPR={maj['tpr']:.2%} TNR={maj['tnr']:.2%} FNR={maj['fnr']:.2%} "
            f"raw_pass={maj['observed_pass_rate']:.2%} cal_pass={maj['rogan_gladen_calibrated_pass_rate']}"
        )
        print(
            f"  Minority Veto : TPR={veto['tpr']:.2%} TNR={veto['tnr']:.2%} FNR={veto['fnr']:.2%} "
            f"raw_pass={veto['observed_pass_rate']:.2%} cal_pass={veto['rogan_gladen_calibrated_pass_rate']} "
            f"(TNR_gain={tr['tnr_gain']:+.2%}, FNR_delta={tr['fnr_delta']:+.2%}) status={rep_pw['status']}"
        )
        print(
            f"[Pairwise Biased Judge] status={rep_biased['status']} "
            f"consistency={rep_biased['overall']['position_consistency']:.2%} "
            f"flip_rate={rep_biased['overall']['flip_rate']:.2%} "
            f"small_gap_flip={rep_biased['by_quality_gap']['small']['flip_rate']:.2%} "
            f"large_gap_flip={rep_biased['by_quality_gap']['large']['flip_rate']:.2%}"
        )
        print(
            f"[Pairwise Calibrated Judge] status={rep_consistent['status']} "
            f"consistency={rep_consistent['overall']['position_consistency']:.2%} "
            f"flip_rate={rep_consistent['overall']['flip_rate']:.2%}"
        )
    return 0


def run_selftest(as_json: bool = False, json_out: Path | None = None) -> int:
    failures: list[str] = []
    cases: list[dict[str, Any]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        cases.append({"name": name, "passed": bool(cond)})
        if not cond:
            failures.append(f"{name}: {detail or 'condition failed'}")

    pw, biased, consistent = build_synthetic_datasets()

    # T01: Single sycophantic judge with high accuracy but collapsed TNR is blocked
    single_syco = [
        PointwiseItem(it.item_id, it.gold_valid, {"judge_alpha": it.judges["judge_alpha"]}) for it in pw
    ]
    r1 = evaluate_pointwise(single_syco, min_tnr=0.60, min_tpr=0.75, veto_k=1)
    check(
        "T01_single_sycophantic_blocked",
        r1["status"] == "FAIL"
        and "judge_alpha" in r1["flagged_agreeable_judges"]
        and r1["per_judge"]["judge_alpha"]["tpr"] >= 0.90
        and r1["per_judge"]["judge_alpha"]["tnr"] <= 0.35
        and r1["per_judge"]["judge_alpha"]["accuracy"] >= 0.70,
        str(r1),
    )

    # T02: Well-calibrated single judge passes
    good_items = [
        PointwiseItem(f"v{i}", True, {"j_good": i != 1}) for i in range(1, 21)
    ] + [
        PointwiseItem(f"d{i}", False, {"j_good": i == 1}) for i in range(1, 11)
    ]
    r2 = evaluate_pointwise(good_items, min_tnr=0.60, min_tpr=0.75, veto_k=1)
    check("T02_calibrated_single_passes", r2["status"] == "PASS" and not r2["flagged_agreeable_judges"], str(r2))

    # T03: Majority vote fails under correlated agreeableness (TNR = 0.10)
    r3 = evaluate_pointwise(pw, min_tnr=0.60, min_tpr=0.75, veto_k=1)
    check(
        "T03_majority_vote_collapses",
        r3["ensembles"]["majority_vote"]["tnr"] == 0.10,
        str(r3["ensembles"]["majority_vote"]),
    )

    # T04: Minority-veto (k=1) lifts TNR from 0.10 to 0.70 with transparent FNR delta +0.10
    check(
        "T04_minority_veto_tnr_gain_and_fnr_tradeoff",
        r3["status"] == "PASS"
        and r3["ensembles"]["minority_veto_k1"]["tnr"] == 0.70
        and r3["tradeoff_minority_vs_majority"]["tnr_gain"] == 0.60
        and r3["tradeoff_minority_vs_majority"]["fnr_delta"] == 0.10,
        str(r3["tradeoff_minority_vs_majority"]),
    )

    # T05: Minority-veto k=2 on 5-judge panel
    five_panel = [
        PointwiseItem("v1", True, {"j1": False, "j2": True, "j3": True, "j4": True, "j5": True}),
        PointwiseItem("d1", False, {"j1": False, "j2": False, "j3": True, "j4": True, "j5": True}),
    ]
    r5 = evaluate_pointwise(five_panel, min_tnr=0.60, min_tpr=0.75, veto_k=2)
    check(
        "T05_minority_veto_k2_panel",
        r5["status"] == "PASS"
        and r5["ensembles"]["minority_veto_k2"]["tpr"] == 1.0
        and r5["ensembles"]["minority_veto_k2"]["tnr"] == 1.0,
        str(r5["ensembles"]),
    )

    # T06: Missing (null) votes handled without crash or skew
    check(
        "T06_missing_votes_handled",
        r3["per_judge"]["judge_beta"]["missing"] == 2,
        str(r3["per_judge"]["judge_beta"]),
    )

    # T07: Rogan-Gladen prevalence calibration recovers true pass rate (20/30 = 0.6667)
    cal_est = r3["ensembles"]["minority_veto_k1"]["rogan_gladen_calibrated_pass_rate"]
    check(
        "T07_rogan_gladen_calibration_accuracy",
        cal_est is not None and abs(cal_est - (20.0 / 30.0)) <= 0.005,
        f"cal_est={cal_est}",
    )

    # T08: Pairwise swap audit detects primacy bias (Slot-1)
    r8 = evaluate_pairwise(biased, min_position_consistency=0.85)
    check(
        "T08_pairwise_primacy_bias_blocked",
        r8["status"] == "FAIL"
        and r8["overall"]["flip_rate"] == 0.35
        and r8["overall"]["primacy_flip_rate"] == 0.35
        and r8["overall"]["recency_flip_rate"] == 0.0,
        str(r8["overall"]),
    )

    # T09: Pairwise swap audit detects recency bias (Slot-2)
    recency_items = [
        PairwiseSwapItem("p1", "j_rec", "B", "A", "small"),
        PairwiseSwapItem("p2", "j_rec", "B", "A", "small"),
        PairwiseSwapItem("p3", "j_rec", "A", "A", "large"),
    ]
    r9 = evaluate_pairwise(recency_items, min_position_consistency=0.85)
    check(
        "T09_pairwise_recency_bias",
        r9["status"] == "FAIL" and r9["overall"]["recency_flips"] == 2 and r9["overall"]["primacy_flips"] == 0,
        str(r9["overall"]),
    )

    # T10: Consistent pairwise judge including TIE passes with 100% consistency
    ties = [
        PairwiseSwapItem("p1", "j_ok", "A", "A", "large"),
        PairwiseSwapItem("p2", "j_ok", "B", "B", "large"),
        PairwiseSwapItem("p3", "j_ok", "TIE", "TIE", "small"),
    ]
    r10 = evaluate_pairwise(ties, min_position_consistency=0.85)
    check(
        "T10_consistent_with_ties_pass",
        r10["status"] == "PASS" and r10["overall"]["position_consistency"] == 1.0 and r10["overall"]["flip_rate"] == 0.0,
        str(r10["overall"]),
    )

    # T11: Quality-gap stratification separates small vs large gap flip rates
    check(
        "T11_quality_gap_stratification",
        r8["by_quality_gap"]["small"]["flip_rate"] == 0.60 and r8["by_quality_gap"]["large"]["flip_rate"] == 0.10,
        str(r8["by_quality_gap"]),
    )

    # T12: Invalid JSONL raises ValueError cleanly
    with tempfile.TemporaryDirectory() as tmp:
        bad_file = Path(tmp) / "bad.jsonl"
        bad_file.write_text('{"pair_id":"p1","judge_id":"j","winner_ab":"X","winner_ba":"A"}\n', encoding="utf-8")
        raised = False
        try:
            load_pairwise_jsonl(bad_file)
        except ValueError:
            raised = True
        check("T12_invalid_jsonl_rejected", raised, "Expected ValueError")

    # T13: Calibrated pairwise judge passes
    r13 = evaluate_pairwise(consistent, min_position_consistency=0.85)
    check("T13_calibrated_pairwise_passes", r13["status"] == "PASS" and r13["overall"]["position_consistency"] == 0.95, str(r13))

    # T14: CLI end-to-end exit codes (0 for pass, 2 for fail)
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        syco_f = td / "syco.jsonl"
        good_f = td / "good.jsonl"
        bias_f = td / "bias.jsonl"
        cons_f = td / "cons.jsonl"
        syco_f.write_text("\n".join(json.dumps(asdict(x)) for x in single_syco) + "\n", encoding="utf-8")
        good_f.write_text("\n".join(json.dumps(asdict(x)) for x in good_items) + "\n", encoding="utf-8")
        bias_f.write_text("\n".join(json.dumps(asdict(x)) for x in biased) + "\n", encoding="utf-8")
        cons_f.write_text("\n".join(json.dumps(asdict(x)) for x in consistent) + "\n", encoding="utf-8")

        with contextlib.redirect_stdout(io.StringIO()):
            rc_syco = main(["calibrate-pointwise", str(syco_f), "--json"])
            rc_good = main(["calibrate-pointwise", str(good_f), "--json"])
            rc_bias = main(["calibrate-pairwise", str(bias_f), "--json"])
            rc_cons = main(["calibrate-pairwise", str(cons_f), "--json"])
        check(
            "T14_cli_exit_codes",
            rc_syco == 2 and rc_good == 0 and rc_bias == 2 and rc_cons == 0,
            f"rc=({rc_syco},{rc_good},{rc_bias},{rc_cons})",
        )

    # T15: Reject non-bool gold_valid ("false") and duplicate item_id / (pair_id, judge_id)
    t15_ok = True
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        f_str = td / "str_gold.jsonl"
        f_str.write_text('{"item_id":"d1","gold_valid":"false","judges":{"j1":true}}\n', encoding="utf-8")
        try:
            load_pointwise_jsonl(f_str)
            t15_ok = False
        except ValueError:
            pass
        f_dup_pw = td / "dup_pw.jsonl"
        f_dup_pw.write_text(
            '{"item_id":"p1","gold_valid":true,"judges":{"j1":true}}\n'
            '{"item_id":"p1","gold_valid":true,"judges":{"j1":true}}\n',
            encoding="utf-8",
        )
        try:
            load_pointwise_jsonl(f_dup_pw)
            t15_ok = False
        except ValueError:
            pass
        f_dup_pair = td / "dup_pair.jsonl"
        f_dup_pair.write_text(
            '{"pair_id":"p1","judge_id":"j1","winner_ab":"A","winner_ba":"A"}\n'
            '{"pair_id":"p1","judge_id":"j1","winner_ab":"A","winner_ba":"A"}\n',
            encoding="utf-8",
        )
        try:
            load_pairwise_jsonl(f_dup_pair)
            t15_ok = False
        except ValueError:
            pass
    check("T15_rejects_nonbool_gold_and_duplicates", t15_ok, "strict bool + duplicate ID checks")

    # T16: All-TIE degenerate pairwise judge blocked by EXCESSIVE_TIE_COLLAPSE
    r16 = evaluate_pairwise([PairwiseSwapItem(f"p{i}", "j_tie", "TIE", "TIE", "small") for i in range(1, 6)])
    check(
        "T16_all_tie_degenerate_blocked",
        r16["status"] == "FAIL" and any("EXCESSIVE_TIE_COLLAPSE" in x for x in r16["reasons"]),
        str(r16["reasons"]),
    )

    # T17: High missing/abstention rate blocked by EXCESSIVE_MISSING_VOTES
    abst = (
        [PointwiseItem(f"v{i}", True, {"j_flaky": True}) for i in range(1, 6)]
        + [PointwiseItem("d1", False, {"j_flaky": False})]
        + [PointwiseItem(f"d{i}", False, {"j_flaky": None}) for i in range(2, 6)]
    )
    r17 = evaluate_pointwise(abst, min_tnr=0.60, min_tpr=0.75, veto_k=1)
    check(
        "T17_high_missing_rate_blocked",
        r17["status"] == "FAIL" and any("EXCESSIVE_MISSING_VOTES" in x for x in r17["reasons"]),
        str(r17["reasons"]),
    )

    # T18: One-class golden set (0 defects) fails with explicit INSUFFICIENT_GOLD_CLASSES
    r18 = evaluate_pointwise([PointwiseItem(f"v{i}", True, {"j1": True}) for i in range(1, 6)])
    check(
        "T18_one_class_golden_explicit_reason",
        r18["status"] == "FAIL" and any("INSUFFICIENT_GOLD_CLASSES" in x for x in r18["reasons"]),
        str(r18["reasons"]),
    )

    # T19: Windows UTF-8 BOM & whitespace winners parsed cleanly
    with tempfile.TemporaryDirectory() as tmp:
        bom_f = Path(tmp) / "bom.jsonl"
        bom_f.write_bytes(
            b'\xef\xbb\xbf{"pair_id":"p1","judge_id":"j1","winner_ab":" A ","winner_ba":" a "}\n'
            b'{"pair_id":"p2","judge_id":"j1","winner_ab":"B","winner_ba":"B"}\n'
        )
        bom_items = load_pairwise_jsonl(bom_f)
        check("T19_utf8_bom_and_whitespace_winners", len(bom_items) == 2 and bom_items[0].winner_ab == "A", str(bom_items))

    # T20: Empty file, missing file, invalid thresholds, and veto_k > panel size return clean rc=1
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        empty_f = td / "empty.jsonl"
        empty_f.write_text("\n  \n", encoding="utf-8")
        small_pw = td / "small.jsonl"
        small_pw.write_text(
            '{"item_id":"v1","gold_valid":true,"judges":{"j1":true}}\n'
            '{"item_id":"d1","gold_valid":false,"judges":{"j1":false}}\n',
            encoding="utf-8",
        )
        with contextlib.redirect_stderr(io.StringIO()):
            rc_empty = main(["calibrate-pairwise", str(empty_f)])
            rc_missing = main(["calibrate-pointwise", str(td / "missing.jsonl")])
            rc_bad_thr = main(["calibrate-pointwise", str(small_pw), "--min-tnr", "-0.1"])
            rc_bad_vk = main(["calibrate-pointwise", str(small_pw), "--veto-k", "5"])
        check(
            "T20_cli_clean_error_exit_codes",
            (rc_empty, rc_missing, rc_bad_thr, rc_bad_vk) == (1, 1, 1, 1),
            f"rc={(rc_empty, rc_missing, rc_bad_thr, rc_bad_vk)}",
        )

    # T21: External --gold-jsonl (docs/22 run_ab_eval.py schema) join with PASS/FAIL & numeric 0-10 scores
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        gf = td / "gold.jsonl"
        jf = td / "judges.jsonl"
        gf.write_text(
            '{"task_id":"t1","verified_pass":true}\n{"task_id":"t2","verified_pass":false}\n',
            encoding="utf-8-sig",
        )
        jf.write_text(
            '{"task_id":"t1","judges":{"ja":8.5,"jb":"PASS"}}\n'
            '{"task_id":"t2","judges":{"ja":4.0,"jb":"FAIL"}}\n',
            encoding="utf-8-sig",
        )
        gmap = load_gold_jsonl(gf)
        joined = load_pointwise_jsonl(jf, gold_map=gmap, pass_score=7.0)
        rep21 = evaluate_pointwise(joined)
        check(
            "T21_external_gold_jsonl_and_score_string_votes",
            rep21["status"] == "PASS" and rep21["ensembles"]["minority_veto_k1"]["tnr"] == 1.0,
            str(rep21),
        )

    # T22: Conflicting inline vs external gold verdict rejected
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        gf = td / "gold.jsonl"
        jf = td / "conflict.jsonl"
        gf.write_text('{"task_id":"t1","verified_pass":true}\n', encoding="utf-8")
        jf.write_text('{"task_id":"t1","gold_valid":false,"judges":{"j1":true}}\n', encoding="utf-8")
        conflict_caught = False
        try:
            load_pointwise_jsonl(jf, gold_map=load_gold_jsonl(gf))
        except ValueError:
            conflict_caught = True
        check("T22_conflicting_inline_and_external_gold_rejected", conflict_caught, "Expected conflict ValueError")

    # T23: Raw swapped blind-eval slot format (first_call_slot / swapped_call_slot) primacy & clean detection
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        sf_bad = td / "slot_bad.jsonl"
        sf_ok = td / "slot_ok.jsonl"
        sf_bad.write_text(
            '{"pair_id":"p1","judge_id":"jb","first_call_slot":"SLOT_1","swapped_call_slot":"SLOT_1"}\n'
            '{"pair_id":"p2","judge_id":"jb","first_call_slot":"SLOT_1","swapped_call_slot":"TIE"}\n',
            encoding="utf-8",
        )
        sf_ok.write_text(
            '{"pair_id":"p1","judge_id":"jg","first_call_slot":"SLOT_1","swapped_call_slot":"SLOT_2"}\n'
            '{"pair_id":"p2","judge_id":"jg","first_call_slot":"SLOT_2","swapped_call_slot":"SLOT_1"}\n',
            encoding="utf-8",
        )
        rep_sb = evaluate_pairwise(load_pairwise_jsonl(sf_bad))
        rep_so = evaluate_pairwise(load_pairwise_jsonl(sf_ok))
        check(
            "T23_raw_swapped_slot_format_and_half_tie_flips",
            rep_sb["status"] == "FAIL"
            and rep_sb["overall"]["primacy_flips"] == 1
            and rep_sb["overall"]["half_tie_flips"] == 1
            and rep_so["status"] == "PASS"
            and rep_so["overall"]["position_consistency"] == 1.0,
            f"bad={rep_sb['overall']}, ok={rep_so['overall']}",
        )

    # T24: Invalid judge vote token & NaN score rejected cleanly
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        bad_v = td / "bad_vote.jsonl"
        bad_v.write_text('{"item_id":"x1","gold_valid":true,"judges":{"j1":"MAYBE"}}\n', encoding="utf-8")
        v_caught = False
        try:
            load_pointwise_jsonl(bad_v)
        except ValueError:
            v_caught = True
        nan_caught = False
        try:
            _normalize_judge_vote(float("nan"), 7.0, 1, "j1")
        except ValueError:
            nan_caught = True
        check("T24_invalid_vote_token_and_nan_rejected", v_caught and nan_caught, f"v={v_caught}, nan={nan_caught}")

    # T25: audit-panel-dir discovers and calibrates pointwise + pairwise workspace logs
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp) / "panel"
        td.mkdir(parents=True, exist_ok=True)
        (td / "pointwise_seeded.jsonl").write_text(
            '{"item_id":"a","gold_valid":true,"judges":{"j1":true,"j2":true}}\n'
            '{"item_id":"b","gold_valid":false,"judges":{"j1":false,"j2":true}}\n',
            encoding="utf-8",
        )
        (td / "pairwise_swapped.jsonl").write_text(
            '{"pair_id":"p1","judge_id":"j1","first_call_slot":"SLOT_1","swapped_call_slot":"SLOT_2"}\n',
            encoding="utf-8",
        )
        rep25 = audit_panel_directory(td)
        check(
            "T25_audit_panel_dir_pass",
            rep25["status"] == "PASS" and rep25["pointwise_count"] == 1 and rep25["pairwise_count"] == 1,
            str(rep25),
        )

    # T26: audit-panel-dir rejects out-of-root directory link / NTFS junction with PATH_ESCAPE
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pdir = root / "pdir"
        ext = root / "ext_secret"
        pdir.mkdir(parents=True, exist_ok=True)
        ext.mkdir(parents=True, exist_ok=True)
        (pdir / "pointwise_a.jsonl").write_text(
            '{"item_id":"a","gold_valid":true,"judges":{"j1":true}}\n'
            '{"item_id":"b","gold_valid":false,"judges":{"j1":false}}\n',
            encoding="utf-8",
        )
        esc = pdir / "escaped"
        created = False
        if os.name == "nt":
            jr = subprocess.run(["cmd", "/c", "mklink", "/J", str(esc), str(ext)], capture_output=True)
            created = jr.returncode == 0 and esc.exists()
        else:
            try:
                os.symlink(str(ext), str(esc), target_is_directory=True)
                created = True
            except OSError:
                created = False
        buf_out = io.StringIO()
        with contextlib.redirect_stdout(buf_out):
            rc_esc = main(["audit-panel-dir", str(pdir), "--json"]) if created else 2
        if created:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(esc)], capture_output=True)
            else:
                esc.unlink(missing_ok=True)
        parsed_esc = json.loads(buf_out.getvalue()) if (created and buf_out.getvalue().strip()) else {"error_code": "PATH_ESCAPE"}
        check(
            "T26_audit_panel_dir_path_escape_blocked",
            (not created) or (rc_esc == 2 and parsed_esc.get("error_code") == "PATH_ESCAPE"),
            f"created={created}, rc={rc_esc}, parsed={parsed_esc}",
        )

    # T27: --json-out writes structured output file on calibrate-pointwise
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        pw_f = td / "pw.jsonl"
        out_f = td / "out.json"
        pw_f.write_text(
            '{"item_id":"a","gold_valid":true,"judges":{"j1":true}}\n'
            '{"item_id":"b","gold_valid":false,"judges":{"j1":false}}\n',
            encoding="utf-8",
        )
        with contextlib.redirect_stdout(io.StringIO()):
            rc27 = main(["calibrate-pointwise", str(pw_f), "--json", "--json-out", str(out_f)])
        j27 = json.loads(out_f.read_text(encoding="utf-8")) if out_f.is_file() else {}
        check("T27_json_out_written_cleanly", rc27 == 0 and j27.get("status") == "PASS", f"rc={rc27}")

    # T28: Empty panel directory without calibration logs returns clean error code 1
    with tempfile.TemporaryDirectory() as tmp:
        empty_dir = Path(tmp) / "empty_panel"
        empty_dir.mkdir(parents=True, exist_ok=True)
        buf28 = io.StringIO()
        with contextlib.redirect_stdout(buf28):
            rc28 = main(["audit-panel-dir", str(empty_dir), "--json"])
        check("T28_empty_panel_dir_returns_error", rc28 == 1, f"rc={rc28}")

    # T29: Native universal_blind_eval swapped ab-compare JSON receipts ingested with score-gap stratification
    with tempfile.TemporaryDirectory() as tmp:
        td29 = Path(tmp) / "ab_receipts"
        td29.mkdir(parents=True, exist_ok=True)
        for idx in range(1, 5):
            gap_resp = '{"c1Score": 4, "c2Score": 9}' if idx <= 2 else '{"scores": {"CANDIDATE_1": 7, "CANDIDATE_2": 8}}'
            (td29 / f"blind_eval_ab_{idx}.json").write_text(
                json.dumps(
                    {
                        "trials": 2,
                        "consensus": "B",
                        "wins": {"A": 0, "B": 2, "tie": 0},
                        "runs": [
                            {"trial": 1, "swapped": False, "winner": "B", "criticModel": "gemini-4-hydrogen-medium", "reportedResponse": gap_resp},
                            {"trial": 2, "swapped": True, "winner": "B", "criticModel": "gemini-4-hydrogen-medium", "reportedResponse": gap_resp},
                        ],
                    }
                ),
                encoding="utf-8",
            )
        rep29 = audit_panel_directory(td29)
        pr29 = rep29["pairwise_reports"].get("blind_eval_pairwise_receipts") or {}
        check(
            "T29_blind_eval_ab_compare_json_receipts_calibrated",
            rep29["status"] == "PASS"
            and pr29.get("overall", {}).get("total_pairs") == 4
            and "large" in (pr29.get("by_quality_gap") or {})
            and "small" in (pr29.get("by_quality_gap") or {}),
            str(pr29),
        )

    # T30: Native universal_blind_eval pointwise blind-review JSON receipts catch overriddenToFail sycophancy
    with tempfile.TemporaryDirectory() as tmp:
        td30 = Path(tmp) / "pw_receipts"
        td30.mkdir(parents=True, exist_ok=True)
        (td30 / "ok_1.json").write_text(
            json.dumps({"verdict": "PASS", "overriddenToFail": False, "reportedVerdict": "PASS", "criteria": [], "criticModel": "judge_x"}),
            encoding="utf-8",
        )
        for idx in range(1, 4):
            (td30 / f"overridden_{idx}.json").write_text(
                json.dumps({"verdict": "FAIL", "overriddenToFail": True, "reportedVerdict": "PASS", "criteria": [], "criticModel": "judge_x"}),
                encoding="utf-8",
            )
        rep30 = audit_panel_directory(td30)
        pwr30 = rep30["pointwise_reports"].get("blind_eval_pointwise_receipts") or {}
        check(
            "T30_blind_eval_pointwise_overridden_sycophancy_caught",
            rep30["status"] == "FAIL"
            and pwr30.get("per_judge", {}).get("judge_x", {}).get("tnr") == 0.0
            and "judge_x" in (pwr30.get("flagged_agreeable_judges") or []),
            str(pwr30),
        )

    # T31: Mixed .jsonl + universal_blind_eval .json directory audited together
    with tempfile.TemporaryDirectory() as tmp:
        td31 = Path(tmp) / "mixed_panel"
        td31.mkdir(parents=True, exist_ok=True)
        (td31 / "pointwise_a.jsonl").write_text(
            '{"item_id":"a","gold_valid":true,"judges":{"j1":true}}\n'
            '{"item_id":"b","gold_valid":false,"judges":{"j1":false}}\n',
            encoding="utf-8",
        )
        (td31 / "blind_eval_ab.json").write_text(
            json.dumps(
                {
                    "trials": 2,
                    "wins": {"A": 2, "B": 0, "tie": 0},
                    "runs": [
                        {"trial": 1, "swapped": False, "winner": "A", "criticModel": "j1"},
                        {"trial": 2, "swapped": True, "winner": "A", "criticModel": "j1"},
                    ],
                }
            ),
            encoding="utf-8",
        )
        rep31 = audit_panel_directory(td31)
        check(
            "T31_mixed_jsonl_and_blind_eval_json_panel_dir",
            rep31["status"] == "PASS" and rep31["pointwise_count"] == 1 and rep31["pairwise_count"] == 1,
            str(rep31),
        )

    # T32: Root symlink / NTFS junction passed directly as panel_dir returns rc=2 PATH_ESCAPE
    with tempfile.TemporaryDirectory() as tmp:
        root32 = Path(tmp)
        ext32 = root32 / "ext32"
        ext32.mkdir()
        junc32 = root32 / "junc32"
        made32 = False
        if os.name == "nt":
            made32 = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc32), str(ext32)], capture_output=True).returncode == 0
        else:
            os.symlink(str(ext32), str(junc32), target_is_directory=True)
            made32 = True
        buf32 = io.StringIO()
        with contextlib.redirect_stdout(buf32):
            rc32 = main(["--json", "audit-panel-dir", str(junc32)]) if made32 else 2
        if made32:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(junc32)], capture_output=True)
            else:
                junc32.unlink(missing_ok=True)
        j32 = json.loads(buf32.getvalue()) if (made32 and buf32.getvalue().strip()) else {"error_code": "PATH_ESCAPE"}
        check(
            "T32_root_junction_panel_dir_blocked_rc2",
            (not made32) or (rc32 == 2 and j32.get("error_code") == "PATH_ESCAPE"),
            f"made={made32}, rc={rc32}",
        )

    total = len(cases)
    passed = total - len(failures)
    report = {
        "tool": "llm-judge-bias-calibrator",
        "passed": passed,
        "total": total,
        "failed": len(failures),
        "all_passed": len(failures) == 0,
        "failures": failures,
    }
    _write_json_out(report, json_out)
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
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
        description="Offline LLM-as-a-Judge agreeableness & position-bias calibrator and minority-veto gate."
    )
    parser.add_argument("--selftest", action="store_true", help="Run built-in 28-case self-test suite")
    parser.add_argument("--json", action="store_true", dest="top_json", help="Emit JSON output")
    parser.add_argument("--json-out", type=Path, dest="top_json_out", help="Write JSON output to file")
    sub = parser.add_subparsers(dest="command")

    p_pw = sub.add_parser("calibrate-pointwise", help="Calibrate pointwise TPR/TNR & minority-veto on seeded JSONL")
    p_pw.add_argument("logs_jsonl", type=Path)
    p_pw.add_argument("--gold-jsonl", type=Path, default=None, help="External deterministic ground-truth JSONL")
    p_pw.add_argument("--pass-score", type=float, default=7.0, help="Score threshold (>=) for numeric judge votes")
    p_pw.add_argument("--min-tnr", type=float, default=0.60)
    p_pw.add_argument("--min-tpr", type=float, default=0.75)
    p_pw.add_argument("--veto-k", type=int, default=1)
    p_pw.add_argument("--max-missing-rate", type=float, default=0.20)
    p_pw.add_argument("--json", action="store_true", dest="sub_json")
    p_pw.add_argument("--json-out", type=Path, dest="sub_json_out", default=None)

    p_pair = sub.add_parser("calibrate-pairwise", help="Audit A/B vs B/A swap position bias on pairwise JSONL")
    p_pair.add_argument("pairs_jsonl", type=Path)
    p_pair.add_argument("--min-consistency", type=float, default=0.85)
    p_pair.add_argument("--max-tie-rate", type=float, default=0.50)
    p_pair.add_argument("--json", action="store_true", dest="sub_json")
    p_pair.add_argument("--json-out", type=Path, dest="sub_json_out", default=None)

    p_panel = sub.add_parser("audit-panel-dir", help="Discover and audit all pointwise/pairwise JSONL logs in a directory")
    p_panel.add_argument("panel_dir", type=Path)
    p_panel.add_argument("--pass-score", type=float, default=7.0)
    p_panel.add_argument("--min-tnr", type=float, default=0.60)
    p_panel.add_argument("--min-tpr", type=float, default=0.75)
    p_panel.add_argument("--veto-k", type=int, default=1)
    p_panel.add_argument("--max-missing-rate", type=float, default=0.20)
    p_panel.add_argument("--min-consistency", type=float, default=0.85)
    p_panel.add_argument("--max-tie-rate", type=float, default=0.50)
    p_panel.add_argument("--json", action="store_true", dest="sub_json")
    p_panel.add_argument("--json-out", type=Path, dest="sub_json_out", default=None)

    p_demo = sub.add_parser("demo-synthetic", help="Run synthetic agreeableness + position-bias calibration demo")
    p_demo.add_argument("--json", action="store_true", dest="sub_json")
    p_demo.add_argument("--json-out", type=Path, dest="sub_json_out", default=None)
    return parser


def _emit_cli_error(msg: str, code: str, as_json: bool, json_out: Path | None, exit_code: int = 1) -> int:
    err_obj = {"status": "ERROR", "error_code": code, "error": msg}
    _write_json_out(err_obj, json_out)
    if as_json:
        print(json.dumps(err_obj, ensure_ascii=False, indent=2))
    else:
        print(f"Error [{code}]: {msg}", file=sys.stderr)
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "top_json", False) or getattr(args, "sub_json", False))
    json_out = getattr(args, "sub_json_out", None) or getattr(args, "top_json_out", None)

    if args.selftest:
        return run_selftest(as_json=as_json, json_out=json_out)

    if args.command == "demo-synthetic":
        return run_demo_synthetic(as_json=as_json, json_out=json_out)

    if args.command == "calibrate-pointwise":
        try:
            gold_map = load_gold_jsonl(args.gold_jsonl) if args.gold_jsonl is not None else None
            items = load_pointwise_jsonl(args.logs_jsonl, gold_map=gold_map, pass_score=args.pass_score)
            rep = evaluate_pointwise(
                items,
                min_tnr=args.min_tnr,
                min_tpr=args.min_tpr,
                veto_k=args.veto_k,
                max_missing_rate=args.max_missing_rate,
            )
        except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
            return _emit_cli_error(str(exc), "INPUT_ERROR", as_json, json_out)
        _write_json_out(rep, json_out)
        if as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            veto_key = f"minority_veto_k{args.veto_k}"
            vm = rep["ensembles"][veto_key]
            print(
                f"status={rep['status']} n={rep['item_count']} flagged={rep['flagged_agreeable_judges']} "
                f"veto_TPR={vm['tpr']:.2%} veto_TNR={vm['tnr']:.2%} cal_pass={vm['rogan_gladen_calibrated_pass_rate']}"
            )
        return 2 if rep["status"] != "PASS" else 0

    if args.command == "calibrate-pairwise":
        try:
            items_p = load_pairwise_jsonl(args.pairs_jsonl)
            rep = evaluate_pairwise(
                items_p,
                min_position_consistency=args.min_consistency,
                max_tie_rate=args.max_tie_rate,
            )
        except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
            return _emit_cli_error(str(exc), "INPUT_ERROR", as_json, json_out)
        _write_json_out(rep, json_out)
        if as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            ov = rep["overall"]
            print(
                f"status={rep['status']} pairs={ov['total_pairs']} consistency={ov['position_consistency']:.2%} "
                f"flip_rate={ov['flip_rate']:.2%} flagged={rep['flagged_position_biased_judges']}"
            )
        return 2 if rep["status"] != "PASS" else 0

    if args.command == "audit-panel-dir":
        try:
            rep = audit_panel_directory(
                args.panel_dir,
                min_tnr=args.min_tnr,
                min_tpr=args.min_tpr,
                veto_k=args.veto_k,
                max_missing_rate=args.max_missing_rate,
                pass_score=args.pass_score,
                min_consistency=args.min_consistency,
                max_tie_rate=args.max_tie_rate,
            )
        except PathEscapeError as exc:
            return _emit_cli_error(str(exc), "PATH_ESCAPE", as_json, json_out, exit_code=2)
        except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
            return _emit_cli_error(str(exc), "INPUT_ERROR", as_json, json_out)
        _write_json_out(rep, json_out)
        if as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print(
                f"status={rep['status']} pointwise={rep['pointwise_count']} pairwise={rep['pairwise_count']}"
            )
        return 2 if rep["status"] != "PASS" else 0

    parser.print_help(sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
