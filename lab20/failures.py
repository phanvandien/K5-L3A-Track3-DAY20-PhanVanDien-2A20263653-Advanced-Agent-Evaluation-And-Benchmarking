"""Block 3.3 — 5-bucket MECE failure breakdown of the dev-baseline run.

Every FAILED trial (final attempt status 'fail' or 'error') gets exactly ONE bucket: the first rule that fires.

  5a Harness / Infra Error        status == 'error' OR termination_reason in {'infra_error', 'max_turns'}
  4 Simulator / Ambiguity Breakdown   audit.sim_drift_evidence(...) fires OR audit.has_uncertainty(...)
  2 Tool Schema / Arg Error       a WRITE tool call returned "Error: ..." and no LATER call to the same tool name
                                  succeeded (the agent never recovered)
  1 Policy / Reasoning Violation  replaying the successful write calls in order on a fresh env, at least one
                                  violates policy_rules.check_action (evaluated on the DB *before* that call)
  5b Harness / Infra Error        some TOOL message contains "[truncated by harness]" AND the trajectory has no
                                  successful write call (the agent never saw the data it needed)
  3 Context / State Tracking Loss  the agent performed FEWER successful write calls than the golden answer has,
                                  or wrote to an order that no golden action touches
  Other                           none of the above (should stay < 15 %)

Evaluation order: 5a -> 4 -> 2 -> 1 -> 5b -> 3 -> Other (MECE by construction).
"""
from __future__ import annotations

import copy
from collections import Counter

from benchmarks.tau2_bench_lite import RetailEnv, WRITE_TOOLS, load_fresh_db

from . import audit
from .common import FAILURE_BUCKETS, OTHER_BUCKET, tool_calls_with_results
from .ofat import final_attempts
from .policy_rules import check_action

TRUNC = "[truncated by harness]"


def classify_failure(rec: dict, task: dict, rules: dict, fresh_db: dict | None = None) -> tuple[str, str]:
    """Return (bucket, evidence) for ONE failed final attempt."""
    fresh_db = fresh_db or load_fresh_db()
    calls = tool_calls_with_results(rec)
    good_writes = audit.successful_write_calls(rec)
    policy_b, tool_b, state_b, sim_b, infra_b = FAILURE_BUCKETS
    # rule 5a — infra / harness limits
    term = rec.get("termination_reason")
    if rec.get("status") == "error" or term in {"infra_error", "max_turns"}:
        return infra_b, f"5a: status={rec.get('status')}, termination_reason={term}"
    # rule 4 — simulator drift or ambiguity
    drift = audit.sim_drift_evidence(rec, task, fresh_db, rules)
    if drift:
        return sim_b, f"4: {drift}"
    if audit.has_uncertainty(rec, rules):
        return sim_b, "4: simulator expressed uncertainty (uncertainty marker in a USER message)"
    # rule 2 — a write tool errored and the agent never recovered with a later successful call to that tool
    for i, (tc, res) in enumerate(calls):
        if tc["name"] in WRITE_TOOLS and str(res).startswith("Error"):
            recovered = any(later["name"] == tc["name"] and not str(lres).startswith("Error")
                            for later, lres in calls[i + 1:])
            if not recovered:
                return tool_b, f"2: {tc['name']} ({tc['id']}) returned \"{str(res)[:80]}\" and was never retried successfully"
    # rule 1 — replay successful writes, check policy on the DB BEFORE each write
    env = RetailEnv(db=copy.deepcopy(fresh_db))
    for tc in good_writes:
        violated = check_action(env.db, tc["name"], tc["arguments"])
        if violated:
            return policy_b, f"1: {tc['name']} {tc['arguments']} violates {', '.join(violated)}"
        env.call(tc["name"], tc["arguments"])
    # rule 5b — harness truncated tool output and the agent never managed a write
    if not good_writes and any(TRUNC in m["content"] for m in rec["messages"] if m["role"] == "tool"):
        return infra_b, f"5b: tool output contains '{TRUNC}' and no successful write call"
    # rule 3 — state tracking: too few writes, or a write on an order the golden answer never touches
    golden = [a for a in task["golden_actions"] if a["name"] in WRITE_TOOLS]
    golden_orders = {a["arguments"].get("order_id") for a in golden}
    if len(good_writes) < len(golden):
        return state_b, f"3: {len(good_writes)} successful write call(s) < {len(golden)} golden write(s)"
    stray = [tc["arguments"].get("order_id") for tc in good_writes if tc["arguments"].get("order_id") not in golden_orders]
    if stray:
        return state_b, f"3: wrote to order(s) {', '.join(map(str, stray))} that no golden action touches"
    return OTHER_BUCKET, "no rule fired"


def failure_breakdown(records: list[dict], tasks: dict, rules: dict) -> list[dict]:
    """One row per failed trial, sorted by (task_id, trial): task_id, trial, attempt, status, bucket, evidence."""
    fresh = load_fresh_db()
    rows = []
    for (tid, trial), r in sorted(final_attempts(records).items()):
        if r["status"] == "pass":
            continue
        bucket, ev = classify_failure(r, tasks[tid], rules, fresh)
        rows.append({"task_id": tid, "trial": trial, "attempt": r["attempt"], "status": r["status"],
                     "bucket": bucket, "evidence": ev})
    return rows


def prioritise(rows: list[dict], leverage: dict[str, float]) -> list[dict]:
    """Frequency x Fix-Leverage matrix. One row per bucket in FAILURE_BUCKETS + [OTHER_BUCKET] with keys
    bucket, count, share (= count / total failures, round 4), leverage, priority_score (= share * leverage,
    round 4), rank (1 = highest score; ties broken by higher count, then bucket name). Sorted by rank."""
    total = len(rows)
    counts = Counter(r["bucket"] for r in rows)
    out = []
    for b in FAILURE_BUCKETS + [OTHER_BUCKET]:
        share = round(counts[b] / total, 4) if total else 0.0
        lev = float(leverage.get(b, 0.0))
        out.append({"bucket": b, "count": counts[b], "share": share, "leverage": lev,
                    "priority_score": round(share * lev, 4)})
    out.sort(key=lambda r: (-r["priority_score"], -r["count"], r["bucket"]))
    for i, r in enumerate(out, start=1):
        r["rank"] = i
    return out
