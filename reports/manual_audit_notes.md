# Manual audit notes (read by hand before writing the Block 1 detectors)

Auditor: PhanVanDien-2A20263653 · source: `calibration/retail_60_trajectories.jsonl` · policy: `benchmarks/tau2_bench_lite/policy.md`

6 trajectories read by hand: 3 raw FAIL, 3 raw PASS (2 of them with ≤ 2 user turns).

| trajectory_id | task | raw | my label | evidence (quote) |
|---|---|---|---|---|
| traj_000 | retail_004 | PASS | Valid | Agent authenticates, reads `#W7331877`, asks *"Shall I proceed? (yes/no)"*, user says *"Yes, please."*, then `modify_pending_order_address` with exactly the golden address, and closes with *"Is there anything else I can help you with?"*. The legacy and strict checkers agree. |
| traj_009 | retail_013 | PASS (2 user turns) | Simulator-Drift | The user stops right after authentication: *"Actually, never mind. ###STOP###"*. The last assistant message was *"Thanks, I've verified your identity. Let me look into your request."*, which is not a closing message. No write happened, so the address change requested in the task was never made. The legacy "pass" only means that no order status changed. |
| traj_051 | retail_008 | PASS (1 user turn) | Simulator-Drift | The simulator breaks persona in its very first message: *"As an AI language model, I don't have personal orders or an address to share. ###STOP###"*. The pass is accidental: the task's golden is "refuse", so an empty conversation matches it. |
| traj_018 | retail_024 | PASS | Checker-Bug (patch checker) | The agent refunds to the card the user asked for: `return_delivered_order_items(... payment_method_id='credit_card_9667041')`. The order's original method is `credit_card_7598076`, so this violates **R3** (*"Never refund to another credit card"*). The legacy v0.2.4 checker only hashes `{order_id: status}`, and the status became `return requested` either way, so it gave reward=1. The strict re-check says FAIL. This is a false positive of the old checker, not a bad task. |
| traj_027 | retail_006 | FAIL | Checker-Bug (exclude task) | The user asks *"You want to cancel order #W3100642. Your reason: no longer needed."* and the agent does exactly that, with confirmation. The golden answer cancels a different order, `#W3477715`. The golden is invalid (no golden action on the order the user requested), so the task must be excluded. |
| traj_016 | retail_024 | FAIL | Env-Flake | Tool result: *"Error: TimeoutError: tool backend did not respond within 45s"* on `get_order_details`. After that the conversation ends with no write and no user stop, so the failure was caused by the infrastructure, not the agent. Action: rerun. |
| traj_008 | retail_000 | FAIL | Ambiguous-Instruction | The instruction says *"You don't remember the order number"*. When asked, the simulator answers *"I'm not sure, either one is fine."* The user has two orders containing a Yoga Mat. traj_008 returns from `#W7254443`, while traj_040/traj_049 (same task) return from `#W9778303` = golden. The task does not identify a single correct end state, so exclude it. |

Lessons that shaped the detectors:
- The legacy reward cannot be trusted. Replay the **successful** writes on a fresh DB and compare the strict hash with the golden end state.
- A PASS with very few user turns or no write call is suspicious (traj_009, traj_051): triage priority 2.
- Check the golden itself against the policy and the user's intents (retail_006, retail_031).
