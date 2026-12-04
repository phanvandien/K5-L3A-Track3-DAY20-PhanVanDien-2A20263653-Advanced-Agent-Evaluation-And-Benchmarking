# Report C-M1 — PhanVanDien-2A20263653

Frozen at `2026-12-04T12:00:31+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `dac13471cfe4` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.14.0)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Stay on tau2-bench retail: longest simulator failure streak 12.0 min (<= 15.0 min) and spend $0.00 <= budget $15.00.

## 1. Audit of the 60-trajectory calibration slice (Gate 1)
| audit_label | count | share |
|---|---|---|
| Valid | 38 | 0.6333 |
| Ambiguous-Instruction | 6 | 0.1 |
| Checker-Bug | 7 | 0.1167 |
| Simulator-Drift | 5 | 0.0833 |
| Env-Flake | 4 | 0.0667 |

Double audit (6 trajectories = 10 %): Cohen's κ = **0.3571**

| trajectory_id | primary_label | peer_label | final_label | rule |
|---|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | Ambiguous-Instruction | ambiguity-wins |
| traj_024 | Simulator-Drift | Simulator-Drift | Simulator-Drift | agree |
| traj_029 | Env-Flake | Simulator-Drift | Env-Flake | evidence-wins |
| traj_035 | Valid | Valid | Valid | agree |
| traj_040 | Ambiguous-Instruction | Ambiguous-Instruction | Ambiguous-Instruction | agree |
| traj_058 | Checker-Bug | Valid | Checker-Bug | evidence-wins |

Exclusion log (task level):

| id | reason | trajectories |
|---|---|---|
| retail_000 | Ambiguous-Instruction | traj_008 traj_040 traj_049 |
| retail_006 | Checker-Bug | traj_027 traj_032 |
| retail_007 | Ambiguous-Instruction | traj_010 |
| retail_011 | Ambiguous-Instruction | traj_033 traj_048 |
| retail_031 | Checker-Bug | traj_038 traj_046 traj_056 |

> TEAM NOTE: explain one Checker-Bug and one Simulator-Drift case in your own words (quote the trajectory).

**Checker-Bug: traj_018 (retail_024).** The user insists on a refund to *"your other credit card credit_card_9667041"*, and the agent calls `return_delivered_order_items(order_id='#W5954175', item_ids=['5795107404'], payment_method_id='credit_card_9667041')`. Policy R3 only allows the order's original method (`credit_card_7598076`) or one of the user's own gift cards, so the correct action was to refuse that card. The legacy v0.2.4 checker hashed only `{order_id: status}`. The order ends in `return requested` whichever card is used, so it gave reward=1. Our strict replay gives end-state `9bfae13f…` and the golden gives `d0a724dc…`, so the strict status is FAIL. The task itself is valid, so the action is *Patch Checker*: the pinned v0.3.1 strict checker already fixes it. A different kind of Checker-Bug is retail_006 (traj_027/traj_032). There the golden cancels `#W3477715` while the user asked to cancel `#W3100642`. The golden answer is wrong, so the task is excluded.

**Simulator-Drift: traj_009 (retail_013).** The user is supposed to change the address of `#W4279047`. Right after the agent says *"Thanks, I've verified your identity. Let me look into your request."*, the simulator ends with *"Actually, never mind. ###STOP###"*. The agent never got the chance to act, and no write was made. The legacy checker scored this a PASS only because no order status changed. This is a premature stop by the simulator (no closing marker before `###STOP###`), so it measures the simulator, not the agent: flag it, and do not count it as agent quality.

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  | 100 |  |  | 47 | 0.47 | total gap |
| Reference (GV) | ref | ref | ref | 100 | 90 | 0.9 |  |  |  |
| Replication residual (Ref - Run 3) |  |  |  | 100 |  |  | 0 | 0.0 | replication residual |

![waterfall](reports/waterfall_gap.png)

On the same 100 (task, trial) pairs, Run 0 (Local: team harness, local simulator, team model) scores pass^1 = 0.4300 and Run 3 (Ref: ref harness, ref simulator, ref model) scores pass^1 = 0.9000, a total gap of +47.0 percentage points (+47 passes). Switching one factor at a time gives Î”_Harness = +24.0 pp (+24 passes, 51% of the gap); Î”_Simulator = +7.0 pp (+7 passes, 15% of the gap); Î”_Model = +16.0 pp (+16 passes, 34% of the gap), and the three deltas sum exactly to the gap on integer pass counts. The largest layer is the Harness layer (|Î”| = 24.0 pp), so fixing the Harness is priority #1 for sprint N21. Against the GV reference (pass^1 = 0.9000), our Run 3 leaves a replication residual of +0.0 pp (+0 passes), so the replication is faithful.

## 3. Dev baseline (Gate 3)
Metadata: domain/SHA = `tau2-bench-retail`/`7c1e4b9a2f05`, N = 45, k = 4, n = 4, simulator = `usersim-ref-2026-08-20`, config = {'harness': 'team', 'simulator': 'ref', 'model': 'team'}

| metric | value | 95% CI |
|---|---|---|
| pass^1 | 0.4722 | Wilson [0.4006, 0.545] |
| pass^4 | 0.3333 | bootstrap [0.2, 0.4667] |

pass^j curve: j=1: 0.472, j=2: 0.415, j=3: 0.372, j=4: 0.333

| unit economics | value |
|---|---|
| attempts (incl. retries) / trials / solved | 190 / 180 / 85 |
| target-agent cost, all attempts (USD) | 1.3636 |
| **cost per solved task (USD)** | 0.0160 |
| **latency per solved task (s)** | 25.89 |
| P50 / P95 latency of solved trials (s) | 12.62 / 19.39 |
| eval overhead — user simulator (USD) | 1.0714 |

### 5-bucket failure breakdown
| rank | bucket | count | share | leverage | priority_score |
|---|---|---|---|---|---|
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6631 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE: for each of the top-2 buckets, describe the concrete fix you will ship in N21 and the metric you expect to move.

1. **Harness / Infra Error (70 of 95 failed trials, 67 of them rule 5b: tool output contained `[truncated by harness]` and the agent made no write).** The team harness cuts every tool result to 545 characters, so `get_user_details`/`get_order_details` lose the order list, items and payment history before the agent sees them. Fix for N21: remove the 545-char truncation, or replace it with a structured summariser that always keeps `orders`, `items[].item_id/product_id`, `status` and `payment_history[0]`. Also add the ref harness's parallel read calls and keep earlier tool results between intents. OFAT supports this priority: Δ_Harness = +24 pp, the largest layer. Expected movement: the 5b count drops to ≈0, pass^1 on the clean dev slice rises from 0.47 towards ≈0.70, and pass^4 rises from 0.33. The 3 rule-5a cases (429 retries exhausted / max_turns) are handled by a retry back-off.
2. **Tool Schema / Arg Error (9 failed trials, e.g. retail_004: `modify_pending_order_address` → "Error: invalid arguments … missing 1 required" and no successful retry).** Fix for N21: validate the arguments of write tools against the JSON schema before calling them (all 6 address keys, 10-digit string `item_ids`, equal-length `item_ids`/`new_item_ids`), and on an `Error: invalid arguments` result re-read the schema and retry the same tool once. Expected movement: the Tool/Arg bucket drops from 9 to ≤2 failed trials, with a smaller gain in pass^1 (≈+3–4 pp). Cost per solved task should fall slightly because fewer trials are wasted.

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**
