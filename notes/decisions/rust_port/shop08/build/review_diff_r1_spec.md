# shop08 diff review r1: spec axis

Scope: `git diff 3161179...HEAD -- scripts native tests logs` against `shop08_plan.md` sections 3-4, AM1 (Sol escalation r1 findings 2-9), Sol plan r2 findings 1-2 and the pre-registration clarifications. Read-only; nothing was run. Conclusion: the rule, cap, fail-closed path, SWAP column, migration, calibration, untrunk, S2 variant, launcher and verdict branches match the spec. The gaps below are in logging and readouts.

## (a) Missing or partial
1. AM1 f8: "log the scalar with gate readouts". Missing. The swap readout in `scripts/shop02_checks.py:144-149` and the lane gates (`scripts/shop08_mac_lanes.sh:121`) never read `shop_swap_bias`.
2. Plan 4 T: "treatment swap share above 20% of shop actions, or undos above half of all swaps". Nothing computes either sign. The new share at `scripts/train_ppo_baseline.py:73,171` is a share of all agent steps, not of shop actions.
3. Plan 3.4 Training: "swap reward cost (0.02 x swaps)" is listed as a TensorBoard record. It exists only in the gate readout (`shop02_checks.py:149`). This is partial and acceptable if it is disclosed.
4. Plan 4 V2: "0 agent swaps at index 32 or more". It is checked only by inference from `masked_taken`. That count is taken against the same mask the policy got (`scripts/shop08_check.py:30-33`), and `swaps.csv` has no table-index column (`shop_swap_rule.py:227`). Recommendation: add the index to the swap log and check it directly.
5. Plan 4 A5: "a shop state ... where only idle entries remain ... both routes". Python covers it only with synthetic tables (`tests/test_shop08_a5.py:531`). Rust covers it only with the cargo unit test (`table.rs` `swap_mask_rules`). The training `SwapLayer` route is not exercised. The test discloses this.

## (b) Not asked for (all benign)
- `--shop-swaps` is refused together with `--am-rule` or the Spectral layer (`train_ppo_baseline.py:350`).
- A new hard assert in panel play (`rust_scripted_shop.py:1073`). If it fires mid-panel, the panel is incomplete and therefore INVALID.
- `NativeEnv::action_masks` now returns a `Result` on the flag-off path too (`native.rs:286`). It cannot fail there.

## (c) Implemented but possibly wrong
6. Plan 3.2: "Each type-15 entry excluded for this reason is counted". On the evaluation route, `_observe_swaps` also runs after AO's scripted steps (`balatro_wrappers.py:364`). As a result, `swap_over_cap` differs between the AO-on and AO-off cells for the same agent behaviour. It also counts once per state, not once per agent decision.
7. Plan 3.2: "a type-15 entry that is legal in the base mask". The Python rule uses the table prefix (`shop_swap_rule.py:69-77,88`), not jackdaw's `env.action_masks()`, which today's fallback reads (`balatro_wrappers.py:264,273`). The two are equal only if jackdaw's mask is always the prefix. A5 parity supports that on the recorded and injected states only. Recommendation: assert `flag_off_raw == prefix` once, or use the engine mask.
