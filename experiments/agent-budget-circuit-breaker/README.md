# Agent Budget & Runaway-Loop Circuit Breaker Gate

Zero-dependency offline mechanical circuit breaker gate for coding-agent session traces (Python 3 stdlib only, assert-free & `python -O` safe).

## What It Enforces

1. **Layer 1 (Session Ceiling + Pre-flight Headroom Warning)**: Caps per-session spend (`--max-session-usd`, default `$10.00`) and tokens (`--max-session-tokens`, default `1,500,000`), emits `LONG_CONTEXT_PRICING_CLIFF` when a step crosses `272,000` input tokens, and emits `L1_PREFLIGHT_HEADROOM_WARN` at 85% of the session cap to guard against post-call overshoot (as documented in `anthropics/claude-code#100111` and observed in real `mini-swe-agent` `cost_limit=$3.00` runs).
2. **Layer 2 (Per-Agent Daily Cap Across Restarts)**: Aggregates spend by `(agent_id, day)` (`--max-agent-daily-usd`, default `$25.00`) so outer retry wrappers cannot bypass Layer 1 by restarting sessions.
3. **Layer 3 (Calibrated Stuck-Loop Detection)**:
   - `L3_ACTION_OBS_LOOP`: identical `(tool_name, action_hash, obs_hash)` repeated `>= 4` consecutive times (OpenHands `StuckDetector` Scenario 1 — catches cheap/exit-0 spin loops).
   - `L3_REPEAT_ERROR_LOOP` (nudge-then-trip): emits non-fatal `L3_REPEAT_ERROR_NUDGE` at streak `N-1` (default 3) and trips at `N` (default 4), avoiding false kills on recoverable 3-error streaks.
   - `L3_ZERO_PROGRESS_LOOP` (exploration-aware): in default `calibrated` mode, novel read-only commands (`tool_status == "ok"` with unseen `action_hash`) count as exploration progress rather than zero-progress spin; `--mode r39_baseline` reproduces the original uncalibrated R39 rules for A/B comparison.
   - `L3_RETRY_AMPLIFICATION`: trips on single-step retry spikes (`>= 5`) or consecutive zero-progress retries (`>= 8`).
4. **Graceful Checkpoint Semantics**: On trip, outputs structured JSON preserving `preserved_last_good_step`, `estimated_saved_usd`, `estimated_saved_tokens`, and `in_flight_revocation_required`.

## Quick Start

```bash
# Run 32-case assert-free self-test (normal and -O, optional --json)
python3 experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py --selftest --json
python3 -O experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py --selftest --json

# Replay 16 real public SWE-bench Verified trajectories (Before R39 baseline vs After calibrated)
python3 experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py replay-public

# Run synthetic runaway vs healthy comparison
python3 experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py demo-synthetic

# Evaluate Claude Code stream-json / project session JSONL, OpenAI Codex CLI exec --json,
# native JSONL, OTel GenAI {spans:[...]}/JSONL, mini-swe-agent .traj.json, or docs/22 run_ab_eval JSONL
# (exit code 0=OK, 2=TRIPPED or PATH_ESCAPE, 1=empty/missing/malformed/null-cost error)
python3 experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py check-trace path/to/trace.jsonl --checkpoint-out checkpoint.json
```

## Real Public Trajectory Corpus (`public_traces/`)

`public_traces/manifest.json` indexes 16 real public `mini-swe-agent-1.1` trajectories extracted from [`tarsur385/swebench-verified-trajectories`](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories) (MIT license) across `claude-opus-4.6`, `claude-4.5-haiku-high`, and `glm-5-high` (9 Resolved + 2 Unresolved `LimitsExceeded` + 5 Unresolved `Submitted`), with upstream URLs and raw `.traj.json` SHA-256 hashes.

## Unverified Boundaries

- Offline trace replay validates rule logic and false-positive/false-negative trade-offs on historical traces; live API gateway interception latency, multi-tenant proxy revocation, and production billing reconciliation remain **unverified**.
- Native Windows clean-env check (PowerShell 5.1 / CPython 3.13.5): `--selftest` (normal & `-O`, 28/28), `replay-public` (16 traces, Resolved FPR `1/9 -> 0/9` and `3/9 -> 0/9`, Runaway TPR `2/2`, Saved `$4.858/$5.204`), `demo-synthetic`, and 3-repo cross-module OTel/A-B/Worktree verification ([2026-12-17 10-module OSS trial](../../docs/research/2026-12-17-budget-breaker-cache-and-routing-oss-trial.md)) all exit `0`.
