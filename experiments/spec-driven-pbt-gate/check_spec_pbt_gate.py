#!/usr/bin/env python3
"""Offline Spec-Driven PBT vs Code-Driven Unit Test Gate (Pure Python 3 Stdlib + Optional Node ESM).

Capabilities:
1. Built-in Credit Ledger reference matrix (`--run-demo` / `--selftest`):
   - Demonstrates how happy-path Code-Driven unit tests produce FALSE GREEN on
     4 spec-violation mutants while seeded Spec-Driven PBT catches and shrinks
     all 4 to minimal 1-3 step counterexamples, and Code-Driven malformed-input
     robustness complements valid-domain PBT.
2. Declarative Real-Module Spec-Driven PBT Probe (`--probe-spec <spec.json>`):
   - Supports Python (`runtime: "python"`, `kind: "stateful" | "function_properties"`)
     and Node.js ESM/CJS (`runtime: "node"`, `kind: "function_properties"`) modules
     strictly confined within `--repo-root` (blocking `..` traversal and symlink /
     Windows NTFS junction escapes; UTF-8 BOM safe).
   - Evaluates Python spec invariants via an AST-whitelisted expression evaluator
     (forbidding private/dunder attribute access) with delta-debugging shrinking
     and optional `--require-mutant-kill` non-vacuity verification.

Exit codes:
  0 - All checks passed (and all required mutants killed)
  1 - Invariant violation, robustness failure, surviving mutant, path escape, or selftest failure
  2 - Missing or invalid CLI flags
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass, field
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import shutil
import string
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import uuid
import warnings


class DomainError(Exception):
    """Structured domain rejection for invalid inputs or disallowed transitions."""


@dataclass
class LedgerSpecOracle:
    """Pure specification model for a Credit Ledger / Quota State Machine."""

    per_tx_limit: int = 100
    available: int = 0
    held: int = 0
    spent: int = 0
    total_granted: int = 0
    active_holds: Dict[str, int] = field(default_factory=dict)
    seen_grants: Dict[str, int] = field(default_factory=dict)

    def _validate_positive_int(self, amount: Any, field_name: str = "amount") -> int:
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise DomainError(f"{field_name} must be an integer")
        if amount <= 0:
            raise DomainError(f"{field_name} must be > 0")
        return amount

    def grant(self, tx_id: str, amount: Any) -> bool:
        amt = self._validate_positive_int(amount)
        if not isinstance(tx_id, str) or not tx_id:
            raise DomainError("tx_id must be a non-empty string")
        if tx_id in self.seen_grants:
            return False
        self.seen_grants[tx_id] = amt
        self.available += amt
        self.total_granted += amt
        return True

    def hold(self, hold_id: str, amount: Any) -> bool:
        amt = self._validate_positive_int(amount)
        if not isinstance(hold_id, str) or not hold_id:
            raise DomainError("hold_id must be a non-empty string")
        if hold_id in self.active_holds:
            raise DomainError("duplicate hold_id")
        if amt > self.per_tx_limit:
            raise DomainError("exceeds per_tx_limit")
        if amt > self.available:
            raise DomainError("insufficient available balance")
        self.available -= amt
        self.held += amt
        self.active_holds[hold_id] = amt
        return True

    def capture(self, hold_id: str, amount: Any) -> bool:
        amt = self._validate_positive_int(amount)
        if hold_id not in self.active_holds:
            raise DomainError("unknown or closed hold_id")
        reserved = self.active_holds[hold_id]
        if amt > reserved:
            raise DomainError("capture exceeds reserved hold amount")
        del self.active_holds[hold_id]
        self.held -= reserved
        self.spent += amt
        self.available += reserved - amt
        return True

    def release(self, hold_id: str) -> bool:
        if hold_id not in self.active_holds:
            raise DomainError("unknown or closed hold_id")
        reserved = self.active_holds.pop(hold_id)
        self.held -= reserved
        self.available += reserved
        return True

    def switch_plan(self, new_limit: Any) -> bool:
        if isinstance(new_limit, bool) or not isinstance(new_limit, int) or new_limit < 0:
            raise DomainError("new_limit must be an integer >= 0")
        self.per_tx_limit = new_limit
        return True

    def snapshot(self) -> Dict[str, Any]:
        return {
            "available": self.available,
            "held": self.held,
            "spent": self.spent,
            "total_granted": self.total_granted,
            "per_tx_limit": self.per_tx_limit,
            "active_holds": dict(self.active_holds),
        }


class CreditLedgerImpl(LedgerSpecOracle):
    """Configurable implementation supporting clean mode or 5 injected mutants."""

    VALID_MODES = (
        "clean",
        "mutant_stale_hold_after_plan_switch",
        "mutant_partial_capture_leak",
        "mutant_limit_off_by_one",
        "mutant_idempotency_replay",
        "mutant_malformed_input_crash",
    )

    def __init__(self, mode: str = "clean", per_tx_limit: int = 100) -> None:
        if mode not in self.VALID_MODES:
            raise ValueError(f"Unknown implementation mode: {mode}")
        super().__init__(per_tx_limit=per_tx_limit)
        self.mode = mode

    def _validate_positive_int(self, amount: Any, field_name: str = "amount") -> int:
        if self.mode == "mutant_malformed_input_crash":
            if isinstance(amount, float) and math.isnan(amount):
                return int(amount)
            val = int(amount)
            if isinstance(amount, bool):
                return val
            if val <= 0:
                raise DomainError(f"{field_name} must be > 0")
            return val
        return super()._validate_positive_int(amount, field_name=field_name)

    def grant(self, tx_id: str, amount: Any) -> bool:
        if self.mode == "mutant_idempotency_replay":
            amt = self._validate_positive_int(amount)
            if not isinstance(tx_id, str) or not tx_id:
                raise DomainError("tx_id must be a non-empty string")
            self.seen_grants[tx_id] = amt
            self.available += amt
            self.total_granted += amt
            return True
        return super().grant(tx_id, amount)

    def hold(self, hold_id: str, amount: Any) -> bool:
        if self.mode == "mutant_limit_off_by_one":
            amt = self._validate_positive_int(amount)
            if not isinstance(hold_id, str) or not hold_id:
                raise DomainError("hold_id must be a non-empty string")
            if hold_id in self.active_holds:
                raise DomainError("duplicate hold_id")
            if amt >= self.per_tx_limit:
                raise DomainError("exceeds per_tx_limit")
            if amt > self.available:
                raise DomainError("insufficient available balance")
            self.available -= amt
            self.held += amt
            self.active_holds[hold_id] = amt
            return True
        return super().hold(hold_id, amount)

    def capture(self, hold_id: str, amount: Any) -> bool:
        if self.mode == "mutant_partial_capture_leak":
            amt = self._validate_positive_int(amount)
            if hold_id not in self.active_holds:
                raise DomainError("unknown or closed hold_id")
            reserved = self.active_holds[hold_id]
            if amt > reserved:
                raise DomainError("capture exceeds reserved hold amount")
            del self.active_holds[hold_id]
            self.held -= reserved
            self.spent += amt
            return True
        return super().capture(hold_id, amount)

    def switch_plan(self, new_limit: Any) -> bool:
        if self.mode == "mutant_stale_hold_after_plan_switch":
            if isinstance(new_limit, bool) or not isinstance(new_limit, int) or new_limit < 0:
                raise DomainError("new_limit must be an integer >= 0")
            self.per_tx_limit = new_limit
            self.active_holds.clear()
            return True
        return super().switch_plan(new_limit)


def _apply_op(target: LedgerSpecOracle, op: Tuple[Any, ...]) -> Tuple[str, Any]:
    kind = op[0]
    try:
        if kind == "grant":
            return ("ok", target.grant(op[1], op[2]))
        if kind == "hold":
            return ("ok", target.hold(op[1], op[2]))
        if kind == "capture":
            return ("ok", target.capture(op[1], op[2]))
        if kind == "release":
            return ("ok", target.release(op[1]))
        if kind == "switch_plan":
            return ("ok", target.switch_plan(op[1]))
        raise ValueError(f"Unsupported op: {op}")
    except DomainError as exc:
        return ("domain_error", str(exc))


def check_spec_invariants(
    impl: CreditLedgerImpl,
    oracle: LedgerSpecOracle,
    op: Tuple[Any, ...],
    impl_res: Tuple[str, Any],
    oracle_res: Tuple[str, Any],
) -> Optional[str]:
    """Verify product-spec invariants after each step. Returns violation tag or None."""
    if impl.available < 0 or impl.held < 0 or impl.spent < 0:
        return "INV_NON_NEGATIVE_BALANCE"
    if impl.available + impl.held + impl.spent != impl.total_granted:
        return "INV_BALANCE_CONSERVATION"
    if sum(impl.active_holds.values()) != impl.held:
        return "INV_ACTIVE_HOLDS_MATCH_HELD"
    if impl_res[0] != oracle_res[0]:
        if op[0] == "hold" and op[2] == oracle.per_tx_limit:
            return "INV_INCLUSIVE_TX_LIMIT_BOUNDARY"
        return f"INV_SPEC_OUTCOME_MISMATCH:{op[0]}"
    if impl.snapshot() != oracle.snapshot():
        if op[0] == "grant":
            return "INV_GRANT_IDEMPOTENCY"
        return f"INV_SPEC_STATE_DIVERGENCE:{op[0]}"
    return None


def eval_sequence(mode: str, ops: List[Tuple[Any, ...]]) -> Optional[Tuple[int, str, Tuple[Any, ...]]]:
    """Run an operation sequence against impl and spec oracle; return first violation."""
    impl = CreditLedgerImpl(mode=mode, per_tx_limit=100)
    oracle = LedgerSpecOracle(per_tx_limit=100)
    for idx, op in enumerate(ops):
        impl_res = _apply_op(impl, op)
        oracle_res = _apply_op(oracle, op)
        violation = check_spec_invariants(impl, oracle, op, impl_res, oracle_res)
        if violation is not None:
            return (idx, violation, op)
    return None


def shrink_sequence(mode: str, ops: List[Tuple[Any, ...]], target_violation: str) -> List[Tuple[Any, ...]]:
    """Deterministic delta-debugging shrinker reducing failing ops to minimal trace."""
    first_fail = eval_sequence(mode, ops)
    if first_fail is None:
        return ops
    best = list(ops[: first_fail[0] + 1])

    improved = True
    while improved and len(best) > 1:
        improved = False
        for i in range(len(best)):
            candidate = best[:i] + best[i + 1 :]
            res = eval_sequence(mode, candidate)
            if res is not None and res[1] == target_violation:
                best = candidate[: res[0] + 1]
                improved = True
                break
    return best


def generate_spec_sequence(rng: random.Random, max_steps: int = 16) -> List[Tuple[Any, ...]]:
    """Generate a valid-domain stateful operation sequence guided by spec concepts."""
    ops: List[Tuple[Any, ...]] = []
    tx_pool = ["tx_a", "tx_b", "tx_c"]
    hold_pool = ["h1", "h2", "h3"]
    current_limit = 100
    steps = rng.randint(4, max_steps)

    for _ in range(steps):
        choice = rng.random()
        if choice < 0.28:
            tx_id = rng.choice(tx_pool)
            amt = rng.choice([20, 50, 100, 150])
            ops.append(("grant", tx_id, amt))
        elif choice < 0.56:
            hold_id = rng.choice(hold_pool)
            amt = rng.choice([10, 25, 40, max(1, current_limit), current_limit + 10])
            ops.append(("hold", hold_id, amt))
        elif choice < 0.74:
            hold_id = rng.choice(hold_pool)
            amt = rng.choice([10, 20, 25, 40, 50])
            ops.append(("capture", hold_id, amt))
        elif choice < 0.88:
            hold_id = rng.choice(hold_pool)
            ops.append(("release", hold_id))
        else:
            current_limit = rng.choice([50, 80, 100, 120])
            ops.append(("switch_plan", current_limit))
    return ops


def run_spec_driven_pbt(mode: str, seed: int = 20261212, examples: int = 120) -> Dict[str, Any]:
    """Run seeded Spec-Driven stateful PBT with minimal counterexample shrinking."""
    rng = random.Random(seed)
    for ex_idx in range(examples):
        ops = generate_spec_sequence(rng)
        res = eval_sequence(mode, ops)
        if res is not None:
            fail_step, violation, _ = res
            shrunk = shrink_sequence(mode, ops, violation)
            return {
                "mode": mode,
                "suite": "spec_driven_pbt",
                "passed": False,
                "examples_run": ex_idx + 1,
                "violation": violation,
                "original_trace_len": fail_step + 1,
                "shrunk_trace_len": len(shrunk),
                "shrunk_counterexample": [list(op) for op in shrunk],
            }
    return {
        "mode": mode,
        "suite": "spec_driven_pbt",
        "passed": True,
        "examples_run": examples,
        "violation": None,
        "original_trace_len": 0,
        "shrunk_trace_len": 0,
        "shrunk_counterexample": [],
    }


def run_code_driven_unit_tests(mode: str) -> Dict[str, Any]:
    """Code-driven unit tests reflecting typical happy-path implementation assumptions.

    Zero `assert` keyword statements so checks remain active under `python -O`.
    """
    failures: List[str] = []

    # Test 1: basic grant + strictly-below-limit hold + full capture
    try:
        l1 = CreditLedgerImpl(mode=mode, per_tx_limit=100)
        c1_g = l1.grant("u_tx_1", 200)
        c1_h = l1.hold("u_h_1", 50)
        c1_c = l1.capture("u_h_1", 50)
        if not (c1_g is True and c1_h is True and c1_c is True and l1.available == 150 and l1.spent == 50 and l1.held == 0):
            failures.append(f"test_basic_full_capture: unexpected state {l1.snapshot()}")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"test_basic_full_capture: {exc}")

    # Test 2: grant + hold + release without plan switch
    try:
        l2 = CreditLedgerImpl(mode=mode, per_tx_limit=100)
        l2.grant("u_tx_2", 120)
        l2.hold("u_h_2", 40)
        c2_r = l2.release("u_h_2")
        if not (c2_r is True and l2.available == 120 and l2.held == 0):
            failures.append(f"test_hold_and_release: unexpected state {l2.snapshot()}")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"test_hold_and_release: {exc}")

    # Test 3: plan switch when idle (no active holds)
    try:
        l3 = CreditLedgerImpl(mode=mode, per_tx_limit=100)
        l3.grant("u_tx_3", 300)
        l3.switch_plan(200)
        l3.hold("u_h_3", 150)
        if not (l3.per_tx_limit == 200 and l3.held == 150):
            failures.append(f"test_idle_plan_switch: unexpected state {l3.snapshot()}")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"test_idle_plan_switch: {exc}")

    # Test 4: clearly-over-limit rejection (150 > 100)
    try:
        l4 = CreditLedgerImpl(mode=mode, per_tx_limit=100)
        l4.grant("u_tx_4", 300)
        rejected = False
        try:
            l4.hold("u_h_4", 150)
        except DomainError:
            rejected = True
        if not rejected:
            failures.append("test_over_limit_rejected: expected DomainError")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"test_over_limit_rejected: {exc}")

    return {
        "mode": mode,
        "suite": "code_driven_unit",
        "passed": len(failures) == 0,
        "tests_run": 4,
        "failures": failures,
    }


def run_code_driven_robustness_tests(mode: str) -> Dict[str, Any]:
    """Code-driven input-robustness checks (complementary to Spec-Driven PBT)."""
    malformed_inputs: List[Tuple[str, Any]] = [
        ("none_amount", None),
        ("non_numeric_str", "12abc"),
        ("nan_float", float("nan")),
        ("bool_true", True),
        ("negative_int", -5),
    ]
    failures: List[str] = []
    for label, bad_val in malformed_inputs:
        ledger = CreditLedgerImpl(mode=mode, per_tx_limit=100)
        try:
            ledger.grant(f"rob_{label}", bad_val)
            failures.append(f"{label}: silently accepted instead of raising DomainError")
        except DomainError:
            pass
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{label}: unhandled {type(exc).__name__}: {exc}")

    return {
        "mode": mode,
        "suite": "code_driven_robustness",
        "passed": len(failures) == 0,
        "tests_run": len(malformed_inputs),
        "failures": failures,
    }


def run_demo_matrix(seed: int, examples: int) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for mode in CreditLedgerImpl.VALID_MODES:
        unit_res = run_code_driven_unit_tests(mode)
        pbt_res = run_spec_driven_pbt(mode, seed=seed, examples=examples)
        rob_res = run_code_driven_robustness_tests(mode)
        rows.append(
            {
                "mode": mode,
                "code_driven_unit_passed": unit_res["passed"],
                "spec_driven_pbt_passed": pbt_res["passed"],
                "spec_pbt_violation": pbt_res["violation"],
                "spec_pbt_shrunk_len": pbt_res["shrunk_trace_len"],
                "spec_pbt_shrunk_counterexample": pbt_res["shrunk_counterexample"],
                "code_driven_robustness_passed": rob_res["passed"],
                "robustness_failures_count": len(rob_res["failures"]),
            }
        )
    return {
        "seed": seed,
        "examples_per_mode": examples,
        "matrix": rows,
    }


# ---------------------------------------------------------------------------
# Declarative Real-Module Spec-Driven PBT Engine (`--probe-spec`)
# ---------------------------------------------------------------------------

SAFE_EVAL_BUILTINS: Dict[str, Any] = {
    "len": len,
    "list": list,
    "tuple": tuple,
    "set": set,
    "dict": dict,
    "sorted": sorted,
    "min": min,
    "max": max,
    "sum": sum,
    "abs": abs,
    "round": round,
    "isinstance": isinstance,
    "all": all,
    "any": any,
    "bool": bool,
    "int": int,
    "float": float,
    "str": str,
    "enumerate": enumerate,
    "range": range,
    "zip": zip,
}

ALLOWED_AST_NODES = (
    ast.Expression,
    ast.BoolOp,
    ast.BinOp,
    ast.UnaryOp,
    ast.Compare,
    ast.IfExp,
    ast.Call,
    ast.keyword,
    ast.Constant,
    ast.Attribute,
    ast.Subscript,
    ast.Slice,
    ast.Name,
    ast.List,
    ast.Tuple,
    ast.Set,
    ast.Dict,
    ast.ListComp,
    ast.SetComp,
    ast.GeneratorExp,
    ast.DictComp,
    ast.comprehension,
    ast.Load,
    ast.Store,
    ast.And,
    ast.Or,
    ast.Not,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.Is,
    ast.IsNot,
    ast.In,
    ast.NotIn,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.USub,
    ast.UAdd,
)


def _is_link_or_junction(path: Path) -> bool:
    try:
        if path.is_symlink() or os.path.islink(str(path)):
            return True
        st = os.lstat(str(path))
        if getattr(st, "st_reparse_tag", 0) != 0:
            return True
    except OSError:
        return True
    return False


def _resolve_confined_module(module_rel_or_abs: str, repo_root: Path) -> Path:
    root_resolved = repo_root.resolve()
    raw = Path(module_rel_or_abs)
    cand = raw if raw.is_absolute() else (root_resolved / raw)
    try:
        resolved = cand.resolve()
        resolved.relative_to(root_resolved)
    except (OSError, ValueError) as exc:
        raise ValueError(
            f"SYMLINK_OR_PATH_ESCAPE: module_path '{module_rel_or_abs}' escapes repo_root '{root_resolved}'"
        ) from exc

    cur = cand
    while True:
        if _is_link_or_junction(cur):
            try:
                cur.resolve().relative_to(root_resolved)
            except (OSError, ValueError) as exc:
                raise ValueError(
                    f"SYMLINK_OR_PATH_ESCAPE: link/junction '{cur}' escapes repo_root '{root_resolved}'"
                ) from exc
        if cur == cur.parent or cur == root_resolved:
            break
        cur = cur.parent

    if not resolved.is_file():
        raise FileNotFoundError(f"Target module not found: {resolved}")
    return resolved


def _compile_safe_invariant(expr_str: str) -> Any:
    tree = ast.parse(expr_str, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_AST_NODES):
            raise ValueError(f"Disallowed AST node '{type(node).__name__}' in invariant: {expr_str}")
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ValueError(f"Private/dunder attribute '{node.attr}' forbidden in spec invariant")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError(f"Dunder identifier '{node.id}' forbidden in spec invariant")
    return compile(tree, "<spec-invariant>", "eval")


def _load_python_module(mod_path: Path) -> Any:
    pkg_parts: List[str] = []
    cur_dir = mod_path.parent
    while (cur_dir / "__init__.py").is_file():
        pkg_parts.append(cur_dir.name)
        if cur_dir == cur_dir.parent:
            break
        cur_dir = cur_dir.parent
    pkg_parts.reverse()
    search_root = str(cur_dir)

    unique_tag = uuid.uuid4().hex[:10]
    mod_name = ".".join(pkg_parts + [f"_pbt_{mod_path.stem}_{unique_tag}"]) if pkg_parts else f"_pbt_{mod_path.stem}_{unique_tag}"
    src_text = mod_path.read_text(encoding="utf-8-sig")
    code_obj = compile(src_text, str(mod_path), "exec")
    spec = importlib.util.spec_from_loader(mod_name, loader=None, origin=str(mod_path))
    if spec is None:
        raise RuntimeError(f"Failed to construct module spec for {mod_path}")
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(mod_path)
    if pkg_parts:
        module.__package__ = ".".join(pkg_parts)

    added = False
    if search_root not in sys.path:
        sys.path.insert(0, search_root)
        added = True
    sys.modules[mod_name] = module
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            exec(code_obj, module.__dict__)  # noqa: S102
    finally:
        if added and search_root in sys.path:
            sys.path.remove(search_root)
    return module


def _gen_from_schema(rng: random.Random, schema: Dict[str, Any]) -> Any:
    gkind = str(schema.get("gen") or "int")
    if gkind == "int":
        return rng.randint(int(schema.get("min", 0)), int(schema.get("max", 100)))
    if gkind == "float":
        lo = float(schema.get("min", 0.0))
        hi = float(schema.get("max", 1.0))
        val = rng.uniform(lo, hi)
        return round(val, int(schema["decimals"])) if "decimals" in schema else val
    if gkind == "choice":
        vals = list(schema.get("values") or [None])
        return rng.choice(vals)
    if gkind == "bool":
        return rng.choice([False, True])
    if gkind == "ascii_token":
        lo = int(schema.get("min_len", 3))
        hi = int(schema.get("max_len", 12))
        alpha = string.ascii_letters + string.digits
        return "".join(rng.choice(alpha) for _ in range(rng.randint(lo, hi)))
    if gkind == "str":
        lo = int(schema.get("min_len", 0))
        hi = int(schema.get("max_len", 16))
        alpha = string.ascii_letters + string.digits + " _-:/."
        return "".join(rng.choice(alpha) for _ in range(rng.randint(lo, hi)))
    if gkind == "list":
        lo = int(schema.get("min_len", 0))
        hi = int(schema.get("max_len", 5))
        elem_s = schema.get("elem") or {"gen": "int", "min": 0, "max": 20}
        return [_gen_from_schema(rng, elem_s) for _ in range(rng.randint(lo, hi))]
    if gkind == "dict_str_int":
        max_items = int(schema.get("max_items", 4))
        n = rng.randint(1, max(1, max_items))
        out: Dict[str, int] = {}
        for _ in range(n):
            k = "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(2, 6)))
            out[k] = rng.randint(-50, 200)
        return out
    if gkind == "tagged_item":
        names = list(schema.get("names") or ["a", "b", "c"])
        nm = rng.choice(names)
        pr = rng.randint(int(schema.get("prio_min", 1)), int(schema.get("prio_max", 50)))
        return {"name": nm, "prio": pr}
    raise ValueError(f"Unsupported generator kind: {gkind}")


def _eval_python_stateful_target(
    mod_path: Path,
    spec_obj: Dict[str, Any],
    seed: int,
    examples: int,
    target_class_override: Optional[str] = None,
) -> Dict[str, Any]:
    module = _load_python_module(mod_path)
    cls_name = target_class_override or str(spec_obj.get("target_class") or "")
    if not cls_name or not hasattr(module, cls_name):
        raise ValueError(f"target_class '{cls_name}' not found in {mod_path.name}")
    cls_obj = getattr(module, cls_name)

    init_args = list(spec_obj.get("init_args") or [])
    init_kwargs = dict(spec_obj.get("init_kwargs") or {})
    ops_specs = list(spec_obj.get("ops") or [])
    inv_specs = list(spec_obj.get("invariants") or [])
    if not ops_specs or not inv_specs:
        raise ValueError("stateful spec requires non-empty 'ops' and 'invariants'")

    compiled_invs = [(str(inv["id"]), _compile_safe_invariant(str(inv["expr"]))) for inv in inv_specs]
    max_steps = max(2, int(spec_obj.get("max_steps", 12)))

    def run_op_trace(trace: List[Tuple[str, str, Tuple[Any, ...]]]) -> Optional[Tuple[int, str]]:
        target = cls_obj(*init_args, **init_kwargs)
        history: List[Tuple[str, Tuple[Any, ...], Any]] = []
        for step_idx, (op_name, method_name, call_args) in enumerate(trace):
            fn = getattr(target, method_name)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    res = fn(*call_args)
            except Exception as exc:  # noqa: BLE001
                return (step_idx, f"UNHANDLED_EXCEPTION:{type(exc).__name__}")
            op_tuple = (op_name, *call_args)
            history.append((op_name, call_args, res))
            env = {
                "target": target,
                "mod": module,
                "op": op_tuple,
                "res": res,
                "history": history,
            }
            for inv_id, code_obj in compiled_invs:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    ok = bool(eval(code_obj, {"__builtins__": SAFE_EVAL_BUILTINS, **env}))  # noqa: S307
                if not ok:
                    return (step_idx, inv_id)
        return None

    rng = random.Random(seed)
    for ex_idx in range(examples):
        n_steps = rng.randint(3, max_steps)
        trace: List[Tuple[str, str, Tuple[Any, ...]]] = []
        for _ in range(n_steps):
            op_s = rng.choice(ops_specs)
            op_name = str(op_s.get("name") or op_s["method"])
            method_name = str(op_s["method"])
            raw_args = [_gen_from_schema(rng, a_s) for a_s in (op_s.get("args") or [])]
            if op_s.get("unpack_tagged_item") and len(raw_args) == 1 and isinstance(raw_args[0], dict):
                ti = raw_args[0]
                call_args: Tuple[Any, ...] = (dict(ti), ti["name"], ti["prio"])
            else:
                call_args = tuple(raw_args)
            trace.append((op_name, method_name, call_args))

        fail = run_op_trace(trace)
        if fail is not None:
            fail_idx, viol = fail
            best = list(trace[: fail_idx + 1])
            improved = True
            while improved and len(best) > 1:
                improved = False
                for i in range(len(best)):
                    cand = best[:i] + best[i + 1 :]
                    c_res = run_op_trace(cand)
                    if c_res is not None and c_res[1] == viol:
                        best = cand[: c_res[0] + 1]
                        improved = True
                        break
            return {
                "passed": False,
                "examples_run": ex_idx + 1,
                "violation": viol,
                "original_trace_len": fail_idx + 1,
                "shrunk_trace_len": len(best),
                "shrunk_counterexample": [[op_n, *list(c_args)] for op_n, _, c_args in best],
            }

    return {
        "passed": True,
        "examples_run": examples,
        "violation": None,
        "original_trace_len": 0,
        "shrunk_trace_len": 0,
        "shrunk_counterexample": [],
    }


def _eval_python_function_properties(
    mod_path: Path,
    spec_obj: Dict[str, Any],
    seed: int,
    examples: int,
) -> Dict[str, Any]:
    module = _load_python_module(mod_path)
    input_schema = dict(spec_obj.get("input_schema") or {})
    inv_specs = list(spec_obj.get("invariants") or [])
    rob_specs = list(spec_obj.get("robustness_cases") or [])
    if not inv_specs:
        raise ValueError("function_properties spec requires non-empty 'invariants'")

    compiled_invs = [(str(inv["id"]), _compile_safe_invariant(str(inv["expr"]))) for inv in inv_specs]
    compiled_robs = [(str(rc["id"]), _compile_safe_invariant(str(rc["expr"]))) for rc in rob_specs if "expr" in rc]

    for rob_id, r_code in compiled_robs:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ok = bool(eval(r_code, {"__builtins__": SAFE_EVAL_BUILTINS, "mod": module}))  # noqa: S307
        except Exception as exc:  # noqa: BLE001
            return {
                "passed": False,
                "examples_run": 0,
                "violation": f"ROBUSTNESS_CRASH:{rob_id}:{type(exc).__name__}",
                "shrunk_trace_len": 1,
                "shrunk_counterexample": [rob_id],
            }
        if not ok:
            return {
                "passed": False,
                "examples_run": 0,
                "violation": f"ROBUSTNESS_FAIL:{rob_id}",
                "shrunk_trace_len": 1,
                "shrunk_counterexample": [rob_id],
            }

    rng = random.Random(seed)
    for ex_idx in range(examples):
        inp = {k: _gen_from_schema(rng, s) for k, s in input_schema.items()}
        for inv_id, code_obj in compiled_invs:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    ok = bool(eval(code_obj, {"__builtins__": SAFE_EVAL_BUILTINS, "mod": module, "inp": inp}))  # noqa: S307
            except Exception as exc:  # noqa: BLE001
                return {
                    "passed": False,
                    "examples_run": ex_idx + 1,
                    "violation": f"UNHANDLED_EXCEPTION:{inv_id}:{type(exc).__name__}",
                    "shrunk_trace_len": 1,
                    "shrunk_counterexample": [inp],
                }
            if not ok:
                return {
                    "passed": False,
                    "examples_run": ex_idx + 1,
                    "violation": inv_id,
                    "shrunk_trace_len": 1,
                    "shrunk_counterexample": [inp],
                }

    return {
        "passed": True,
        "examples_run": examples,
        "violation": None,
        "shrunk_trace_len": 0,
        "shrunk_counterexample": [],
    }


NODE_ESM_PROBE_RUNNER = r"""
import fs from "node:fs";
import module from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const realRoot = payload.repoRoot ? fs.realpathSync(payload.repoRoot) : path.dirname(fs.realpathSync(payload.modulePath));

function isInsideRepo(fp) {
  try {
    const rp = fs.realpathSync(fp);
    const rel = path.relative(realRoot, rp);
    return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
  } catch {
    return false;
  }
}

function buildWorkspaceMap(repoRoot) {
  const map = new Map();
  if (!repoRoot || !fs.existsSync(repoRoot)) return map;
  const skip = new Set([".git", "node_modules", "dist", "build", ".next", ".turbo", ".svelte-kit", ".cache", "coverage"]);
  function walk(dir, depth) {
    if (depth > 4) return;
    let entries;
    try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
    for (const e of entries) {
      if (e.isDirectory() && !e.isSymbolicLink() && !skip.has(e.name)) {
        const sub = path.join(dir, e.name);
        if (!isInsideRepo(sub)) continue;
        const pkgJson = path.join(sub, "package.json");
        if (fs.existsSync(pkgJson)) {
          try {
            const pkg = JSON.parse(fs.readFileSync(pkgJson, "utf8"));
            if (typeof pkg.name === "string") {
              const cands = ["src/index.ts", "src/index.tsx", "src/index.mts", "src/index.js", "src/index.mjs", "index.ts", "index.js", "index.mjs"];
              for (const c of cands) {
                const fp = path.join(sub, c);
                if (fs.existsSync(fp) && fs.statSync(fp).isFile() && isInsideRepo(fp)) {
                  map.set(pkg.name, fp);
                  break;
                }
              }
              map.set(pkg.name + "__dir", sub);
            }
          } catch {}
        }
        walk(sub, depth + 1);
      }
    }
  }
  walk(repoRoot, 0);
  return map;
}

const wsMap = buildWorkspaceMap(realRoot);

function tryResolveTsFile(baseCand) {
  if (fs.existsSync(baseCand) && fs.statSync(baseCand).isFile()) return baseCand;
  const exts = [".ts", ".tsx", ".mts", ".js", ".mjs", "/index.ts", "/index.tsx", "/index.mts", "/index.js", "/index.mjs"];
  for (const ext of exts) {
    const full = baseCand + ext;
    if (fs.existsSync(full) && fs.statSync(full).isFile()) return full;
  }
  return null;
}

function elideUnusedImports(jsCode) {
  return jsCode.replace(/import\s*\{([^}]*)\}\s*from\s*(['"][^'"]+['"])\s*;?/g, (full, inner, fromLit) => {
    const body = jsCode.replace(full, "");
    const specs = inner.split(",").map((s) => s.trim()).filter(Boolean);
    const kept = [];
    for (const sp of specs) {
      if (sp.startsWith("type ")) continue;
      const parts = sp.split(/\s+as\s+/);
      const local = (parts[1] || parts[0]).trim();
      if (!local) continue;
      const esc = local.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      if (new RegExp(`\\b${esc}\\b`).test(body)) kept.push(sp);
    }
    return kept.length === 0 ? "" : `import { ${kept.join(", ")} } from ${fromLit};`;
  });
}

function extractImportedNamesFromParent(parentFp, specifier) {
  const names = new Set();
  try {
    const src = fs.readFileSync(parentFp, "utf8");
    const esc = specifier.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const re = new RegExp(`(?:import|export)\\s*\\{([^}]+)\\}\\s*from\\s*['"]${esc}['"]`, "g");
    let m;
    while ((m = re.exec(src)) !== null) {
      for (const raw of m[1].split(",")) {
        const s = raw.trim().replace(/^type\s+/, "");
        if (!s) continue;
        const orig = s.split(/\s+as\s+/)[0].trim();
        if (/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(orig) && orig !== "default") names.add(orig);
      }
    }
  } catch {}
  return [...names];
}

if (typeof module.registerHooks === "function") {
  module.registerHooks({
    resolve(specifier, context, nextResolve) {
      try {
        const res = nextResolve(specifier, context);
        if (res.url && res.url.startsWith("file:")) {
          const targetFp = fileURLToPath(res.url);
          if (!targetFp.includes(`${path.sep}node_modules${path.sep}`) && !isInsideRepo(targetFp)) {
            throw new Error(`SYMLINK_OR_PATH_ESCAPE: transitive import '${specifier}' escapes repo_root`);
          }
        }
        return res;
      } catch (err) {
        if (String(err && err.message || "").includes("SYMLINK_OR_PATH_ESCAPE")) throw err;
        if (wsMap.has(specifier)) {
          const wsHit = wsMap.get(specifier);
          if (!isInsideRepo(wsHit)) throw new Error(`SYMLINK_OR_PATH_ESCAPE: workspace package '${specifier}' escapes repo_root`);
          return nextResolve(pathToFileURL(wsHit).href, context);
        }
        for (const [k, v] of wsMap.entries()) {
          if (k.endsWith("__dir")) {
            const pkgName = k.slice(0, -5);
            if (specifier.startsWith(pkgName + "/")) {
              const subRel = specifier.slice(pkgName.length + 1);
              const hit = tryResolveTsFile(path.join(v, "src", subRel)) || tryResolveTsFile(path.join(v, subRel));
              if (hit) {
                if (!isInsideRepo(hit)) throw new Error(`SYMLINK_OR_PATH_ESCAPE: workspace subpath '${specifier}' escapes repo_root`);
                return nextResolve(pathToFileURL(hit).href, context);
              }
            }
          }
        }
        if (context.parentURL && context.parentURL.startsWith("file:")) {
          const parentFp = fileURLToPath(context.parentURL);
          if (specifier.startsWith("./") || specifier.startsWith("../") || specifier === "." || specifier === "..") {
            const baseDir = path.dirname(parentFp);
            const cand = path.resolve(baseDir, specifier);
            let hit = null;
            if (specifier.endsWith(".js")) hit = tryResolveTsFile(cand.slice(0, -3));
            if (!hit) hit = tryResolveTsFile(cand);
            if (hit) {
              if (!isInsideRepo(hit)) throw new Error(`SYMLINK_OR_PATH_ESCAPE: relative import '${specifier}' escapes repo_root`);
              return nextResolve(pathToFileURL(hit).href, context);
            }
          } else if (!specifier.startsWith("node:") && !specifier.startsWith("file:") && !specifier.startsWith("data:") && !path.isAbsolute(specifier)) {
            const names = extractImportedNamesFromParent(parentFp, specifier);
            const namedDecls = names.map((n) => `export const ${n} = stub;`).join("\n");
            const stubSrc = `const fail = () => { throw new Error("Uninstalled external package invoked: " + ${JSON.stringify(specifier)}); };\nconst stub = new Proxy(fail, { get(_, p) { if (p === Symbol.toPrimitive) return fail; return stub; }, apply: fail, construct: fail });\nexport default stub;\n${namedDecls}\n`;
            return { url: "data:text/javascript," + encodeURIComponent(stubSrc), shortCircuit: true };
          }
        }
        throw err;
      }
    },
    load(url, context, nextLoad) {
      if (url.startsWith("file:") && /\.(ts|tsx|mts)$/i.test(url) && typeof module.stripTypeScriptTypes === "function") {
        const fp = fileURLToPath(url);
        if (!fp.includes(`${path.sep}node_modules${path.sep}`) && !isInsideRepo(fp)) {
          throw new Error(`SYMLINK_OR_PATH_ESCAPE: loaded TS module escapes repo_root`);
        }
        let raw = fs.readFileSync(fp, "utf8");
        if (raw.charCodeAt(0) === 0xFEFF) raw = raw.slice(1);
        raw = raw.replace(/(?:^|\n)[ \t]*import\s*\{([^}]+)\}\s*from\s*['"][^'"]+['"]\s*;?/g, (full, inner) => {
          const specs = inner.split(",").map((s) => s.trim()).filter(Boolean);
          return specs.length > 0 && specs.every((s) => /^type\s+/.test(s)) ? "\n" : full;
        });
        let js;
        try {
          js = module.stripTypeScriptTypes(raw, { mode: "transform" });
        } catch {
          js = module.stripTypeScriptTypes(raw, { mode: "strip" });
        }
        js = elideUnusedImports(js);
        return { format: "module", source: js, shortCircuit: true };
      }
      return nextLoad(url, context);
    },
  });
}

const exports = await import(pathToFileURL(payload.modulePath).href);

if (payload.kind === "stateful") {
  const Cls = exports[payload.targetClass] || (exports.default && exports.default[payload.targetClass]);
  if (typeof Cls !== "function") {
    process.stdout.write(JSON.stringify({ passed: false, examples_run: 0, violation: `MISSING_CLASS:${payload.targetClass}`, original_trace_len: 0, shrunk_trace_len: 0, shrunk_counterexample: [] }));
    process.exit(0);
  }
  const compiledInvs = (payload.invariants || []).map((inv) => ({
    id: inv.id,
    fn: new Function("target", "exports", `return Boolean(${inv.expr});`),
  }));
  function runOpTrace(trace) {
    let inst;
    try {
      inst = new Cls(...(payload.initArgs || []));
    } catch (err) {
      return { idx: 0, viol: `INIT_EXCEPTION:${err && err.name ? err.name : "Error"}` };
    }
    for (let i = 0; i < trace.length; i++) {
      const [, methodName, callArgs] = trace[i];
      try {
        if (typeof inst[methodName] !== "function") return { idx: i, viol: `MISSING_METHOD:${methodName}` };
        inst[methodName](...callArgs);
      } catch (err) {
        return { idx: i, viol: `OP_EXCEPTION:${methodName}:${err && err.name ? err.name : "Error"}` };
      }
      for (const inv of compiledInvs) {
        let ok = false;
        try {
          ok = inv.fn(inst, exports);
        } catch (err) {
          return { idx: i, viol: `UNHANDLED_EXCEPTION:${inv.id}:${err && err.name ? err.name : "Error"}` };
        }
        if (!ok) return { idx: i, viol: inv.id };
      }
    }
    return null;
  }
  const traces = payload.traces || [];
  for (let exIdx = 0; exIdx < traces.length; exIdx++) {
    const trace = traces[exIdx];
    const fail = runOpTrace(trace);
    if (fail !== null) {
      let best = trace.slice(0, fail.idx + 1);
      let improved = true;
      while (improved && best.length > 1) {
        improved = false;
        for (let i = 0; i < best.length; i++) {
          const cand = best.slice(0, i).concat(best.slice(i + 1));
          const cRes = runOpTrace(cand);
          if (cRes !== null && cRes.viol === fail.viol) {
            best = cand.slice(0, cRes.idx + 1);
            improved = true;
            break;
          }
        }
      }
      process.stdout.write(JSON.stringify({
        passed: false,
        examples_run: exIdx + 1,
        violation: fail.viol,
        original_trace_len: fail.idx + 1,
        shrunk_trace_len: best.length,
        shrunk_counterexample: best.map(([opN, , cArgs]) => [opN, ...cArgs]),
      }));
      process.exit(0);
    }
  }
  process.stdout.write(JSON.stringify({
    passed: true,
    examples_run: traces.length,
    violation: null,
    original_trace_len: 0,
    shrunk_trace_len: 0,
    shrunk_counterexample: [],
  }));
  process.exit(0);
}

for (const rc of payload.robustnessCases || []) {
  let threw = false;
  try {
    const fn = exports[rc.call];
    if (typeof fn !== "function") {
      process.stdout.write(JSON.stringify({ passed: false, examples_run: 0, violation: `MISSING_EXPORT:${rc.call}`, shrunk_trace_len: 1, shrunk_counterexample: [rc] }));
      process.exit(0);
    }
    fn(...(rc.args || []));
  } catch (_err) {
    threw = true;
  }
  if (Boolean(rc.expect_error) !== threw) {
    process.stdout.write(JSON.stringify({
      passed: false,
      examples_run: 0,
      violation: `ROBUSTNESS_FAIL:${rc.id}`,
      shrunk_trace_len: 1,
      shrunk_counterexample: [rc],
    }));
    process.exit(0);
  }
}

const compiled = (payload.invariants || []).map((inv) => ({
  id: inv.id,
  fn: new Function("exports", "inp", `return Boolean(${inv.expr});`),
}));

let runCount = 0;
for (const inp of payload.inputs || []) {
  runCount += 1;
  for (const inv of compiled) {
    let ok = false;
    try {
      ok = inv.fn(exports, inp);
    } catch (err) {
      process.stdout.write(JSON.stringify({
        passed: false,
        examples_run: runCount,
        violation: `UNHANDLED_EXCEPTION:${inv.id}:${err && err.name ? err.name : "Error"}`,
        shrunk_trace_len: 1,
        shrunk_counterexample: [inp],
      }));
      process.exit(0);
    }
    if (!ok) {
      process.stdout.write(JSON.stringify({
        passed: false,
        examples_run: runCount,
        violation: inv.id,
        shrunk_trace_len: 1,
        shrunk_counterexample: [inp],
      }));
      process.exit(0);
    }
  }
}

process.stdout.write(JSON.stringify({
  passed: true,
  examples_run: runCount,
  violation: null,
  shrunk_trace_len: 0,
  shrunk_counterexample: [],
}));
"""


def _invoke_node_probe_runner(stdin_payload: str) -> Dict[str, Any]:
    node_bin = shutil.which("node")
    if not node_bin:
        raise RuntimeError("Node.js runtime ('node') not found in PATH")
    proc = subprocess.run(
        [node_bin, "--no-warnings", "--input-type=module", "-e", NODE_ESM_PROBE_RUNNER],
        input=stdin_payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Node ESM probe failed: {proc.stderr.strip()[:280]}")
    return json.loads(proc.stdout)


def _eval_node_function_properties(
    mod_path: Path,
    spec_obj: Dict[str, Any],
    seed: int,
    examples: int,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    input_schema = dict(spec_obj.get("input_schema") or {})
    inv_specs = list(spec_obj.get("invariants") or [])
    rob_specs = list(spec_obj.get("robustness_cases") or [])
    if not inv_specs:
        raise ValueError("node function_properties spec requires non-empty 'invariants'")

    rng = random.Random(seed)
    inputs = [{k: _gen_from_schema(rng, s) for k, s in input_schema.items()} for _ in range(examples)]
    stdin_payload = json.dumps(
        {
            "kind": "function_properties",
            "modulePath": str(mod_path),
            "repoRoot": str(repo_root) if repo_root else str(mod_path.parent),
            "invariants": inv_specs,
            "robustnessCases": rob_specs,
            "inputs": inputs,
        }
    )
    return _invoke_node_probe_runner(stdin_payload)


def _eval_node_stateful_target(
    mod_path: Path,
    spec_obj: Dict[str, Any],
    seed: int,
    examples: int,
    target_class_override: Optional[str] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    cls_name = str(target_class_override or spec_obj.get("target_class") or "")
    if not cls_name:
        raise ValueError("node stateful spec requires 'target_class'")
    ops_specs = list(spec_obj.get("operations") or [])
    inv_specs = list(spec_obj.get("invariants") or [])
    if not ops_specs or not inv_specs:
        raise ValueError("node stateful spec requires non-empty 'operations' and 'invariants'")
    init_args = list(spec_obj.get("init_args") or [])
    max_steps = max(2, min(int(spec_obj.get("max_steps", 10)), 50))
    rng = random.Random(seed)
    traces: List[List[List[Any]]] = []
    for _ in range(examples):
        n_steps = rng.randint(3, max_steps)
        tr: List[List[Any]] = []
        for _ in range(n_steps):
            op_s = rng.choice(ops_specs)
            op_name = str(op_s.get("name") or op_s["method"])
            method_name = str(op_s["method"])
            raw_args = [_gen_from_schema(rng, a_s) for a_s in (op_s.get("args") or [])]
            tr.append([op_name, method_name, raw_args])
        traces.append(tr)
    stdin_payload = json.dumps(
        {
            "kind": "stateful",
            "modulePath": str(mod_path),
            "repoRoot": str(repo_root) if repo_root else str(mod_path.parent),
            "targetClass": cls_name,
            "initArgs": init_args,
            "invariants": inv_specs,
            "traces": traces,
        }
    )
    return _invoke_node_probe_runner(stdin_payload)


def _run_single_probe_target(
    mod_path: Path,
    spec_obj: Dict[str, Any],
    seed: int,
    examples: int,
    target_class_override: Optional[str] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    runtime = str(spec_obj.get("runtime") or "python").lower()
    kind = str(spec_obj.get("kind") or "stateful").lower()
    if runtime == "python":
        if kind == "stateful":
            return _eval_python_stateful_target(
                mod_path,
                spec_obj,
                seed=seed,
                examples=examples,
                target_class_override=target_class_override,
            )
        if kind == "function_properties":
            return _eval_python_function_properties(mod_path, spec_obj, seed=seed, examples=examples)
        raise ValueError(f"Unsupported python probe kind: {kind}")
    if runtime == "node":
        if kind == "function_properties":
            return _eval_node_function_properties(mod_path, spec_obj, seed=seed, examples=examples, repo_root=repo_root)
        if kind == "stateful":
            return _eval_node_stateful_target(
                mod_path,
                spec_obj,
                seed=seed,
                examples=examples,
                target_class_override=target_class_override,
                repo_root=repo_root,
            )
        raise ValueError(f"Unsupported node probe kind: {kind}")
    raise ValueError(f"Unsupported probe runtime: {runtime}")


def run_probe_spec(
    spec_path: Path,
    repo_root: Optional[Path],
    seed: int,
    examples: int,
    require_mutant_kill: bool = False,
) -> Dict[str, Any]:
    if not spec_path.is_file():
        raise FileNotFoundError(f"Spec JSON not found: {spec_path}")
    spec_obj = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    if not isinstance(spec_obj, dict):
        raise ValueError("Spec JSON root must be an object")

    effective_root = Path(repo_root).resolve() if repo_root else spec_path.resolve().parent
    mod_rel = str(spec_obj.get("module_path") or "")
    if not mod_rel:
        raise ValueError("Spec JSON missing 'module_path'")

    target_mod_path = _resolve_confined_module(mod_rel, effective_root)
    primary = _run_single_probe_target(target_mod_path, spec_obj, seed=seed, examples=examples, repo_root=effective_root)

    mutants_cfg = list(spec_obj.get("mutants") or [])
    mutant_results: List[Dict[str, Any]] = []
    mutants_killed = 0

    for idx, m_cfg in enumerate(mutants_cfg):
        if not isinstance(m_cfg, dict):
            raise ValueError(f"Mutant #{idx} must be a JSON object")
        m_id = str(m_cfg.get("id") or f"mutant_{idx}")
        m_mod_rel = str(m_cfg.get("module_path") or mod_rel)
        m_mod_path = _resolve_confined_module(m_mod_rel, effective_root)
        m_cls_override = str(m_cfg["target_class"]) if "target_class" in m_cfg else None
        m_res = _run_single_probe_target(
            m_mod_path,
            spec_obj,
            seed=seed,
            examples=examples,
            target_class_override=m_cls_override,
            repo_root=effective_root,
        )
        killed = m_res.get("passed") is False
        if killed:
            mutants_killed += 1
        mutant_results.append(
            {
                "id": m_id,
                "killed": killed,
                "violation": m_res.get("violation"),
                "shrunk_trace_len": m_res.get("shrunk_trace_len", 0),
                "shrunk_counterexample": m_res.get("shrunk_counterexample", []),
            }
        )

    overall_passed = bool(primary.get("passed")) and int(primary.get("examples_run") or 0) > 0
    failure_reason = primary.get("violation")

    if overall_passed and require_mutant_kill:
        if len(mutants_cfg) == 0:
            overall_passed = False
            failure_reason = "MISSING_MUTANTS_FOR_NON_VACUITY_CHECK"
        elif mutants_killed < len(mutants_cfg):
            surviving = [m["id"] for m in mutant_results if not m["killed"]]
            overall_passed = False
            failure_reason = f"SURVIVING_MUTANT:{','.join(surviving)}"
    elif overall_passed and mutants_cfg and mutants_killed < len(mutants_cfg):
        surviving = [m["id"] for m in mutant_results if not m["killed"]]
        overall_passed = False
        failure_reason = f"SURVIVING_MUTANT:{','.join(surviving)}"

    return {
        "mode": "probe-spec",
        "runtime": str(spec_obj.get("runtime") or "python"),
        "kind": str(spec_obj.get("kind") or "stateful"),
        "module_path": mod_rel,
        "seed": seed,
        "passed": overall_passed,
        "examples_run": primary.get("examples_run", 0),
        "violation": failure_reason,
        "original_trace_len": primary.get("original_trace_len", 0),
        "shrunk_trace_len": primary.get("shrunk_trace_len", 0),
        "shrunk_counterexample": primary.get("shrunk_counterexample", []),
        "mutants_total": len(mutants_cfg),
        "mutants_killed": mutants_killed,
        "mutants": mutant_results,
    }


def run_selftest(seed: int = 20261212, examples: int = 120) -> Dict[str, Any]:
    """Run 28 deterministic positive, negative, boundary, complementarity, and probe-spec self-tests."""
    checks: List[Tuple[str, Callable[[], Tuple[bool, str]]]] = []

    def add(name: str, fn: Callable[[], Tuple[bool, str]]) -> None:
        checks.append((name, fn))

    # 1. Clean passes Spec-Driven PBT
    add(
        "01_clean_passes_spec_pbt",
        lambda: (
            (r := run_spec_driven_pbt("clean", seed=seed, examples=examples))["passed"],
            f"examples={r['examples_run']} violation={r['violation']}",
        ),
    )

    # 2. Clean passes Code-Driven unit + robustness
    add(
        "02_clean_passes_code_unit_and_robustness",
        lambda: (
            (u := run_code_driven_unit_tests("clean"))["passed"]
            and (rb := run_code_driven_robustness_tests("clean"))["passed"],
            f"unit={u['passed']} robustness={rb['passed']}",
        ),
    )

    # 3-4. Stale hold after plan switch
    add(
        "03_stale_hold_false_green_on_code_unit",
        lambda: (
            (u := run_code_driven_unit_tests("mutant_stale_hold_after_plan_switch"))["passed"],
            f"unit_passed={u['passed']}",
        ),
    )
    add(
        "04_stale_hold_caught_and_shrunk_by_spec_pbt",
        lambda: (
            (
                (r := run_spec_driven_pbt("mutant_stale_hold_after_plan_switch", seed=seed, examples=examples))["passed"]
                is False
                and r["violation"] == "INV_ACTIVE_HOLDS_MATCH_HELD"
                and 1 <= r["shrunk_trace_len"] <= 3
            ),
            f"violation={r['violation']} shrunk_len={r['shrunk_trace_len']}",
        ),
    )

    # 5-6. Partial capture balance leak
    add(
        "05_partial_capture_false_green_on_code_unit",
        lambda: (
            (u := run_code_driven_unit_tests("mutant_partial_capture_leak"))["passed"],
            f"unit_passed={u['passed']}",
        ),
    )
    add(
        "06_partial_capture_caught_and_shrunk_by_spec_pbt",
        lambda: (
            (
                (r := run_spec_driven_pbt("mutant_partial_capture_leak", seed=seed, examples=examples))["passed"]
                is False
                and r["violation"] == "INV_BALANCE_CONSERVATION"
                and 1 <= r["shrunk_trace_len"] <= 3
            ),
            f"violation={r['violation']} shrunk_len={r['shrunk_trace_len']}",
        ),
    )

    # 7-8. Inclusive limit off-by-one
    add(
        "07_limit_off_by_one_false_green_on_code_unit",
        lambda: (
            (u := run_code_driven_unit_tests("mutant_limit_off_by_one"))["passed"],
            f"unit_passed={u['passed']}",
        ),
    )
    add(
        "08_limit_off_by_one_caught_and_shrunk_by_spec_pbt",
        lambda: (
            (
                (r := run_spec_driven_pbt("mutant_limit_off_by_one", seed=seed, examples=examples))["passed"] is False
                and r["violation"] == "INV_INCLUSIVE_TX_LIMIT_BOUNDARY"
                and 1 <= r["shrunk_trace_len"] <= 3
            ),
            f"violation={r['violation']} shrunk_len={r['shrunk_trace_len']}",
        ),
    )

    # 9-10. Idempotency replay
    add(
        "09_idempotency_replay_false_green_on_code_unit",
        lambda: (
            (u := run_code_driven_unit_tests("mutant_idempotency_replay"))["passed"],
            f"unit_passed={u['passed']}",
        ),
    )
    add(
        "10_idempotency_replay_caught_and_shrunk_by_spec_pbt",
        lambda: (
            (
                (r := run_spec_driven_pbt("mutant_idempotency_replay", seed=seed, examples=examples))["passed"] is False
                and r["violation"] == "INV_GRANT_IDEMPOTENCY"
                and 1 <= r["shrunk_trace_len"] <= 3
            ),
            f"violation={r['violation']} shrunk_len={r['shrunk_trace_len']}",
        ),
    )

    # 11. Complementarity
    def check_complementarity() -> Tuple[bool, str]:
        pbt_r = run_spec_driven_pbt("mutant_malformed_input_crash", seed=seed, examples=examples)
        rob_r = run_code_driven_robustness_tests("mutant_malformed_input_crash")
        ok = pbt_r["passed"] is True and rob_r["passed"] is False and len(rob_r["failures"]) >= 3
        return ok, f"spec_pbt={pbt_r['passed']} rob={rob_r['passed']}"

    add("11_complementarity_malformed_input_caught_by_robustness", check_complementarity)

    # 12. Determinism
    def check_determinism() -> Tuple[bool, str]:
        r1 = run_spec_driven_pbt("mutant_partial_capture_leak", seed=seed, examples=examples)
        r2 = run_spec_driven_pbt("mutant_partial_capture_leak", seed=seed, examples=examples)
        ok = (
            r1["violation"] == r2["violation"]
            and r1["shrunk_counterexample"] == r2["shrunk_counterexample"]
            and r1["examples_run"] == r2["examples_run"]
        )
        return ok, f"reproducible={ok}"

    add("12_deterministic_seed_reproducibility", check_determinism)

    # 13. Zero raw `assert` statements in source (safe under python -O)
    def check_no_raw_assert() -> Tuple[bool, str]:
        own_src = Path(__file__).read_text(encoding="utf-8-sig")
        raw_lines = [idx for idx, ln in enumerate(own_src.splitlines(), 1) if ln.lstrip().startswith("assert ")]
        return len(raw_lines) == 0, f"raw_assert_lines={raw_lines} optimize={sys.flags.optimize}"

    add("13_zero_raw_assert_python_O_safe", check_no_raw_assert)

    # 14..28: Real `--probe-spec` engine checks (stateful Python, function_properties Python, Node ESM, security & boundary)
    with tempfile.TemporaryDirectory(prefix="pbt_selftest_") as tmp_s:
        troot = Path(tmp_s)

        (troot / "kv_store.py").write_text(
            "class MultiKV:\n"
            "    def __init__(self):\n"
            "        self._d = {}\n"
            "    def append(self, k, v):\n"
            "        self._d.setdefault(k, []).append(v)\n"
            "    def replace(self, k, v):\n"
            "        self._d[k] = [v]\n"
            "    def getall(self, k):\n"
            "        return list(self._d.get(k, []))\n"
            "class BrokenKV(MultiKV):\n"
            "    def replace(self, k, v):\n"
            "        if len(self._d.get(k, [])) >= 2:\n"
            "            self._d[k].append(v)\n"
            "        else:\n"
            "            self._d[k] = [v]\n",
            encoding="utf-8",
        )
        kv_spec = {
            "runtime": "python",
            "kind": "stateful",
            "module_path": "kv_store.py",
            "target_class": "MultiKV",
            "max_steps": 10,
            "ops": [
                {"name": "append", "method": "append", "args": [{"gen": "choice", "values": ["a", "b"]}, {"gen": "int", "min": 1, "max": 9}]},
                {"name": "replace", "method": "replace", "args": [{"gen": "choice", "values": ["a", "b"]}, {"gen": "int", "min": 10, "max": 19}]},
            ],
            "invariants": [
                {"id": "INV_REPLACE_ONE", "expr": "(op[0] != 'replace') or (target.getall(op[1]) == [op[2]])"}
            ],
        }
        kv_spec_p = troot / "kv_clean.json"
        kv_spec_p.write_text(json.dumps(kv_spec), encoding="utf-8")
        r14 = run_probe_spec(kv_spec_p, repo_root=troot, seed=seed, examples=40)
        add("14_probe_spec_python_stateful_clean_passes", lambda r=r14: (r["passed"] is True and r["examples_run"] == 40, f"r={r}"))

        kv_mut_p = troot / "kv_mut.json"
        kv_mut_p.write_text(json.dumps(dict(kv_spec, target_class="BrokenKV")), encoding="utf-8")
        r15 = run_probe_spec(kv_mut_p, repo_root=troot, seed=seed, examples=40)
        add(
            "15_probe_spec_python_stateful_mutant_caught_and_shrunk",
            lambda r=r15: (r["passed"] is False and r["violation"] == "INV_REPLACE_ONE" and 1 <= r["shrunk_trace_len"] <= 3, f"r={r}"),
        )

        kv_kill_p = troot / "kv_kill.json"
        kv_kill_p.write_text(
            json.dumps(dict(kv_spec, mutants=[{"id": "m_broken", "target_class": "BrokenKV"}])),
            encoding="utf-8",
        )
        r16 = run_probe_spec(kv_kill_p, repo_root=troot, seed=seed, examples=40, require_mutant_kill=True)
        add("16_require_mutant_kill_passes_when_killed", lambda r=r16: (r["passed"] is True and r["mutants_killed"] == 1, f"r={r}"))

        kv_surv_p = troot / "kv_survive.json"
        kv_surv_p.write_text(
            json.dumps(dict(kv_spec, mutants=[{"id": "m_same", "target_class": "MultiKV"}])),
            encoding="utf-8",
        )
        r17 = run_probe_spec(kv_surv_p, repo_root=troot, seed=seed, examples=30, require_mutant_kill=True)
        add(
            "17_require_mutant_kill_blocks_surviving_mutant",
            lambda r=r17: (r["passed"] is False and str(r["violation"]).startswith("SURVIVING_MUTANT"), f"r={r}"),
        )

        r18 = run_probe_spec(kv_spec_p, repo_root=troot, seed=seed, examples=20, require_mutant_kill=True)
        add(
            "18_require_mutant_kill_blocks_empty_mutants",
            lambda r=r18: (r["passed"] is False and r["violation"] == "MISSING_MUTANTS_FOR_NON_VACUITY_CHECK", f"r={r}"),
        )

        # 19 & 20: Python function_properties + robustness_cases
        (troot / "codec.py").write_text(
            "def enc(s: str) -> str:\n    return 'v1:' + s\n"
            "def dec(raw: str):\n    return raw[3:] if isinstance(raw, str) and raw.startswith('v1:') else None\n",
            encoding="utf-8",
        )
        (troot / "codec_bad_rob.py").write_text(
            "def enc(s: str) -> str:\n    return 'v1:' + s\n"
            "def dec(raw: str):\n    return raw[3:]\n",
            encoding="utf-8",
        )
        codec_spec = {
            "runtime": "python",
            "kind": "function_properties",
            "module_path": "codec.py",
            "input_schema": {"tok": {"gen": "ascii_token", "min_len": 2, "max_len": 10}},
            "invariants": [{"id": "INV_RT", "expr": "mod.dec(mod.enc(inp['tok'])) == inp['tok']"}],
            "robustness_cases": [{"id": "bad_prefix", "expr": "mod.dec('corrupt') is None"}],
        }
        c_ok_p = troot / "codec_ok.json"
        c_ok_p.write_text(json.dumps(codec_spec), encoding="utf-8")
        r19 = run_probe_spec(c_ok_p, repo_root=troot, seed=seed, examples=30)
        add("19_python_function_properties_clean_passes", lambda r=r19: (r["passed"] is True, f"r={r}"))

        c_bad_p = troot / "codec_bad.json"
        c_bad_p.write_text(json.dumps(dict(codec_spec, module_path="codec_bad_rob.py")), encoding="utf-8")
        r20 = run_probe_spec(c_bad_p, repo_root=troot, seed=seed, examples=30)
        add(
            "20_python_function_properties_robustness_caught",
            lambda r=r20: (r["passed"] is False and str(r["violation"]).startswith("ROBUSTNESS_FAIL"), f"r={r}"),
        )

        # 21 & 22: Node ESM function_properties clean + mutant failure
        (troot / "clamp.mjs").write_text(
            "export function clampUnit(x) {\n"
            "  if (!(typeof x === 'number' && !Number.isNaN(x))) throw new Error('nan');\n"
            "  return Math.min(1, Math.max(0, x));\n"
            "}\n",
            encoding="utf-8",
        )
        (troot / "clamp_bad.mjs").write_text(
            "export function clampUnit(x) {\n  return x;\n}\n",
            encoding="utf-8",
        )
        node_spec = {
            "runtime": "node",
            "kind": "function_properties",
            "module_path": "clamp.mjs",
            "input_schema": {"x": {"gen": "float", "min": -2.0, "max": 3.0, "decimals": 2}},
            "invariants": [{"id": "INV_UNIT", "expr": "(() => { const y = exports.clampUnit(inp.x); return y >= 0 && y <= 1; })()"}],
            "robustness_cases": [{"id": "reject_str", "call": "clampUnit", "args": ["bad"], "expect_error": True}],
        }
        ns_ok_p = troot / "node_ok.json"
        ns_ok_p.write_text(json.dumps(node_spec), encoding="utf-8")
        r21 = run_probe_spec(ns_ok_p, repo_root=troot, seed=seed, examples=25)
        add("21_node_esm_probe_clean_passes", lambda r=r21: (r["passed"] is True and r["examples_run"] == 25, f"r={r}"))

        ns_bad_p = troot / "node_bad.json"
        ns_bad_p.write_text(json.dumps(dict(node_spec, module_path="clamp_bad.mjs")), encoding="utf-8")
        r22 = run_probe_spec(ns_bad_p, repo_root=troot, seed=seed, examples=25)
        add("22_node_esm_probe_mutant_blocked", lambda r=r22: (r["passed"] is False, f"r={r}"))

        # 23: UTF-8 BOM spec JSON & UTF-8 BOM Python module
        (troot / "bom_mod.py").write_bytes("\ufeffdef ident(x):\n    return x\n".encode("utf-8"))
        bom_sp = troot / "bom_spec.json"
        bom_sp.write_bytes(
            (
                "\ufeff"
                + json.dumps(
                    {
                        "runtime": "python",
                        "kind": "function_properties",
                        "module_path": "bom_mod.py",
                        "input_schema": {"v": {"gen": "int", "min": 0, "max": 5}},
                        "invariants": [{"id": "INV_ID", "expr": "mod.ident(inp['v']) == inp['v']"}],
                    }
                )
            ).encode("utf-8")
        )
        r23 = run_probe_spec(bom_sp, repo_root=troot, seed=seed, examples=15)
        add("23_utf8_bom_spec_and_module_supported", lambda r=r23: (r["passed"] is True, f"r={r}"))

        # 24: `../` path escape outside `--repo-root` rejected fail-closed
        sub_box = troot / "box"
        sub_box.mkdir()
        esc_sp = sub_box / "esc.json"
        esc_sp.write_text(json.dumps(dict(kv_spec, module_path="../kv_store.py")), encoding="utf-8")
        esc_blocked = False
        try:
            run_probe_spec(esc_sp, repo_root=sub_box, seed=seed, examples=10)
        except ValueError as exc:
            esc_blocked = "SYMLINK_OR_PATH_ESCAPE" in str(exc)
        add("24_parent_traversal_escape_blocked", lambda ok=esc_blocked: (ok, f"esc_blocked={ok}"))

        # 25: Out-of-root directory symlink / NTFS junction blocked
        link_p = sub_box / "junc_out"
        linked = False
        try:
            link_p.symlink_to(troot, target_is_directory=True)
            linked = True
        except OSError:
            if os.name == "nt":
                linked = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_p), str(troot)], capture_output=True).returncode == 0
        junc_blocked = True
        if linked:
            junc_sp = sub_box / "junc.json"
            junc_sp.write_text(json.dumps(dict(kv_spec, module_path="junc_out/kv_store.py")), encoding="utf-8")
            junc_blocked = False
            try:
                run_probe_spec(junc_sp, repo_root=sub_box, seed=seed, examples=10)
            except ValueError as exc:
                junc_blocked = "SYMLINK_OR_PATH_ESCAPE" in str(exc)
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(link_p)], capture_output=True)
            else:
                link_p.unlink(missing_ok=True)
        add("25_symlink_or_junction_escape_blocked", lambda ok=junc_blocked: (ok, f"junc_blocked={ok}"))

        # 26: Dunder / private attribute access in invariant expression rejected by AST whitelist
        priv_rejected = False
        try:
            _compile_safe_invariant("target._d == {}")
        except ValueError:
            priv_rejected = True
        add("26_private_dunder_invariant_ast_blocked", lambda ok=priv_rejected: (ok, f"priv_rejected={ok}"))

        # 27 & 28: Missing spec file & malformed JSON via `main()` return rc=1 cleanly
        rc_miss = main(["--probe-spec", str(troot / "no_such_spec.json")])
        bad_json_p = troot / "broken.json"
        bad_json_p.write_text("{invalid", encoding="utf-8")
        rc_badj = main(["--probe-spec", str(bad_json_p)])
        add("27_missing_spec_file_returns_rc1", lambda rc=rc_miss: (rc == 1, f"rc={rc}"))
        add("28_malformed_spec_json_returns_rc1", lambda rc=rc_badj: (rc == 1, f"rc={rc}"))

        # 29: Generator/comprehension expressions inside stateful invariants access `target` cleanly
        kv_gen_p = troot / "kv_genexpr.json"
        kv_gen_p.write_text(
            json.dumps(
                dict(
                    kv_spec,
                    invariants=[
                        {
                            "id": "INV_GENEXPR_SCOPE",
                            "expr": "all(len(target.getall(k)) >= 1 for k in ['a', 'b'] if len(target.getall(k)) > 0)",
                        }
                    ],
                )
            ),
            encoding="utf-8",
        )
        r29 = run_probe_spec(kv_gen_p, repo_root=troot, seed=seed, examples=20)
        add("29_generator_expr_scope_in_stateful_invariant", lambda r=r29: (r["passed"] is True, f"r={r}"))

        # 30: Node TypeScript enum + parameter property + directory index.ts barrel + workspace @scope/pkg
        ts_ws = troot / "ts_ws"
        (ts_ws / "packages" / "math" / "src").mkdir(parents=True)
        (ts_ws / "packages" / "math" / "package.json").write_text('{"name": "@demo/math"}\n', encoding="utf-8")
        (ts_ws / "packages" / "math" / "src" / "index.ts").write_text(
            "export enum Side { Left = 'left', Right = 'right' }\n"
            "export class Scaler { constructor(private factor: number) {} scale(v: number): number { return v * this.factor; } }\n"
            "export type UnusedType = { a: number };\n",
            encoding="utf-8",
        )
        (ts_ws / "packages" / "app" / "sub").mkdir(parents=True)
        (ts_ws / "packages" / "app" / "sub" / "index.ts").write_text(
            "import { Side, Scaler, UnusedType } from '@demo/math';\n"
            "export function mirror(v: number, s: Side = Side.Left): number {\n"
            "  const sc = new Scaler(1).scale(v);\n"
            "  return s === Side.Left ? -Math.abs(sc) : Math.abs(sc);\n"
            "}\n",
            encoding="utf-8",
        )
        (ts_ws / "packages" / "app" / "entry.ts").write_text("export { mirror } from './sub';\n", encoding="utf-8")
        ts30_sp = ts_ws / "ts30.json"
        ts30_sp.write_text(
            json.dumps({
                "runtime": "node",
                "kind": "function_properties",
                "module_path": "packages/app/entry.ts",
                "input_schema": {"v": {"gen": "int", "min": -50, "max": 50}},
                "invariants": [{"id": "INV_MIRROR", "expr": "exports.mirror(inp.v, 'left') <= 0 && exports.mirror(inp.v, 'right') >= 0"}],
            }),
            encoding="utf-8",
        )
        r30 = run_probe_spec(ts30_sp, repo_root=ts_ws, seed=seed, examples=20)
        add("30_node_ts_enum_barrel_and_workspace_pkg", lambda r=r30: (r["passed"] is True and r["examples_run"] == 20, f"r={r}"))

        # 31: Node TypeScript stateful class PBT + counterexample shrinking
        (ts_ws / "counter.ts").write_text(
            "export class SafeCounter {\n"
            "  private n = 0;\n"
            "  add(k: number): void { if (k > 0) this.n = Math.min(100, this.n + k); }\n"
            "  sub(k: number): void { if (k > 0) this.n = Math.max(0, this.n - k); }\n"
            "  val(): number { return this.n; }\n"
            "}\n"
            "export class UnderflowCounter extends SafeCounter {\n"
            "  override sub(k: number): void { if (k > 0) (this as any).n -= k; }\n"
            "}\n",
            encoding="utf-8",
        )
        ts31_sp = ts_ws / "ts31.json"
        ts31_sp.write_text(
            json.dumps({
                "runtime": "node",
                "kind": "stateful",
                "module_path": "counter.ts",
                "target_class": "SafeCounter",
                "operations": [
                    {"name": "add", "method": "add", "args": [{"gen": "int", "min": 1, "max": 20}]},
                    {"name": "sub", "method": "sub", "args": [{"gen": "int", "min": 1, "max": 20}]},
                ],
                "invariants": [{"id": "INV_NONNEG", "expr": "target.val() >= 0 && target.val() <= 100"}],
                "mutants": [{"id": "underflow", "target_class": "UnderflowCounter"}],
            }),
            encoding="utf-8",
        )
        r31 = run_probe_spec(ts31_sp, repo_root=ts_ws, seed=seed, examples=30, require_mutant_kill=True)
        add(
            "31_node_ts_stateful_class_pbt_and_shrink",
            lambda r=r31: (r["passed"] is True and r["mutants_killed"] == 1 and 1 <= r["mutants"][0]["shrunk_trace_len"] <= 2, f"r={r}"),
        )

        # 32: Transitive relative import escaping --repo-root inside Node TS module blocked fail-closed
        (troot / "outside_leak.ts").write_text("export const X = 9;\n", encoding="utf-8")
        (ts_ws / "bad_imp.ts").write_text("import { X } from '../outside_leak';\nexport const f = () => X;\n", encoding="utf-8")
        ts32_sp = ts_ws / "ts32.json"
        ts32_sp.write_text(
            json.dumps({
                "runtime": "node",
                "kind": "function_properties",
                "module_path": "bad_imp.ts",
                "input_schema": {"v": {"gen": "int", "min": 1, "max": 3}},
                "invariants": [{"id": "INV_ESC", "expr": "exports.f() === 9"}],
            }),
            encoding="utf-8",
        )
        esc32_blocked = False
        try:
            run_probe_spec(ts32_sp, repo_root=ts_ws, seed=seed, examples=10)
        except RuntimeError as exc:
            esc32_blocked = "SYMLINK_OR_PATH_ESCAPE" in str(exc)
        add("32_node_transitive_import_escape_blocked", lambda ok=esc32_blocked: (ok, f"blocked={ok}"))

    results = []
    passed_count = 0
    for name, fn in checks:
        ok, detail = fn()
        if ok:
            passed_count += 1
        results.append({"name": name, "passed": bool(ok), "detail": detail})

    return {
        "tool": "spec-driven-pbt-gate",
        "seed": seed,
        "examples_per_mode": examples,
        "total": len(results),
        "passed": passed_count,
        "failed": len(results) - passed_count,
        "all_passed": passed_count == len(results),
        "tests": results,
        "demo_matrix": run_demo_matrix(seed=seed, examples=examples)["matrix"],
    }


def parse_args(argv: List[str]) -> argparse.Namespace:
    if not argv:
        sys.stderr.write("error: specify --selftest, --run-demo, or --probe-spec <spec.json>\n")
        sys.exit(2)
    parser = argparse.ArgumentParser(
        description="Offline Spec-Driven PBT vs Code-Driven Unit Test Gate (pure stdlib + optional Node ESM)."
    )
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument("--selftest", action="store_true", help="Run 28 deterministic assert-free self-tests.")
    mode_group.add_argument("--run-demo", action="store_true", help="Run Credit Ledger comparison matrix with shrunk counterexamples.")
    mode_group.add_argument("--probe-spec", type=str, default="", help="Path to declarative JSON spec probe for a real Python/Node module.")
    parser.add_argument("--repo-root", type=str, default="", help="Workspace root containment boundary for --probe-spec.")
    parser.add_argument("--require-mutant-kill", action="store_true", help="Fail closed unless declared mutants in --probe-spec are killed.")
    parser.add_argument("--seed", type=int, default=20261212, help="Deterministic RNG seed (must be >= 0).")
    parser.add_argument("--examples", type=int, default=120, help="Number of seeded PBT sequences per mode (10..2000).")
    parser.add_argument("--json", action="store_true", help="Print structured JSON report to stdout.")
    parser.add_argument("--json-out", type=str, default="", help="Optional path to write JSON report.")
    args = parser.parse_args(argv)
    if args.seed < 0:
        sys.stderr.write("error: --seed must be >= 0\n")
        sys.exit(2)
    if args.examples < 10 or args.examples > 2000:
        sys.stderr.write("error: --examples must be between 10 and 2000\n")
        sys.exit(2)
    return args


def _write_json_out(path_str: str, payload: Dict[str, Any]) -> None:
    if not path_str:
        return
    out_path = Path(path_str)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    if args.selftest:
        report = run_selftest(seed=args.seed, examples=args.examples)
        _write_json_out(args.json_out, report)
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(f"SELFTEST {report['passed']}/{report['total']} passed (seed={args.seed}, examples={args.examples})")
            for item in report["tests"]:
                status = "PASS" if item["passed"] else "FAIL"
                print(f"  [{status}] {item['name']}: {item['detail']}")
        return 0 if report["all_passed"] else 1

    if args.probe_spec:
        try:
            probe_report = run_probe_spec(
                Path(args.probe_spec),
                repo_root=Path(args.repo_root) if args.repo_root else None,
                seed=args.seed,
                examples=args.examples,
                require_mutant_kill=args.require_mutant_kill,
            )
        except (
            FileNotFoundError,
            IsADirectoryError,
            OSError,
            SyntaxError,
            UnicodeDecodeError,
            ValueError,
            RuntimeError,
            json.JSONDecodeError,
        ) as exc:
            err_payload = {"mode": "probe-spec", "passed": False, "error": str(exc)}
            _write_json_out(args.json_out, err_payload)
            if args.json:
                print(json.dumps(err_payload, indent=2, ensure_ascii=False))
            else:
                print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        _write_json_out(args.json_out, probe_report)
        if args.json:
            print(json.dumps(probe_report, indent=2, ensure_ascii=False))
        else:
            tag = "PASS" if probe_report["passed"] else "FAIL"
            print(
                f"[PROBE-SPEC {tag}] {probe_report['module_path']} ({probe_report['runtime']}/{probe_report['kind']}): "
                f"examples={probe_report['examples_run']} violation={probe_report['violation']} "
                f"mutants={probe_report['mutants_killed']}/{probe_report['mutants_total']}"
            )
        return 0 if probe_report["passed"] else 1

    demo = run_demo_matrix(seed=args.seed, examples=args.examples)
    _write_json_out(args.json_out, demo)
    if args.json:
        print(json.dumps(demo, indent=2, ensure_ascii=False))
    else:
        print(f"DEMO MATRIX (seed={args.seed}, examples={args.examples})")
        for row in demo["matrix"]:
            print(
                f"  {row['mode']}: unit={row['code_driven_unit_passed']} | "
                f"spec_pbt={row['spec_driven_pbt_passed']} ({row['spec_pbt_violation']}, shrunk={row['spec_pbt_shrunk_len']}) | "
                f"robustness={row['code_driven_robustness_passed']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
