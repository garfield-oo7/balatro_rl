# A2 council step 2 (the `v3-a2` diff: evaluator fields and ABLATION_A2): Claude Opus 5.5, effort high, 14 Dec 2026

Saved by the coordinator from the delegate's final message; local paths shortened. Reviewed `git diff 5fad5af3
origin/v3-a2` (8bf74223, 6d8e486b). Coordinator's checks: `notes/decisions/v3/ablation_a2/council.md`.

**Q1, are the new fields correct?** Yes, with one edge case in distinct blinds (finding 1). Skip slot and tag: both correct, checked against the engine. Voucher key: correct; jackdaw documents `entity_target` as the shop-voucher index. Win rate by skips: the bucketing is correct, but the field is confounded by game length (finding 2).

**Q2, does the diff change play or any reported number?** No. Play is byte-identical to the base, and the old v3.0 output reproduces every existing summary key exactly.

**Q3, is `ABLATION_A2` v3.0's recipe with only three changes?** Yes. Against v3.0's real `manifest.json`, it differs only in `gamma` (0.99), `gae_lambda` (0.95) and `run_name`.

**Q4, would the new tests catch a broken feature?** Mostly. They would catch a wrong slot, wrong counts and broken summaries. They would not catch a wrong tag or a wrong voucher index (finding 3).

### Blockers
None.

### Other findings, ranked
1. **Distinct blinds count Ante-0 blinds** (`scripts/v3_eval.py:317-320`). When Hieroglyph is redeemed in the shop after Ante 1's Small or Big, the ante drops to 0, and `(0,Big)` and `(0,Boss)` are counted as new blinds. My driver reproduced it on deals 1098283 and 1098300: the beaten pairs were `[(1,Small),(0,Big),(0,Boss),(1,Small)]`, so blinds = 4 and distinct = 3. Distinct can therefore exceed real progress by up to 2 and can exceed 24. Fix: count only pairs with `1 <= ante <= 8`, or state the behaviour in the docstring. Not a blocker: a secondary readout; in v3.0's 3,000 V3_DEV games distinct equalled blinds in every game.
2. **`win_rate_by_skips` is confounded by how long a game lasts** (readout only). A game lost in Ante 1 can skip at most twice, while a win has 16 chances to skip. v3.0's buckets climb from 3.0% (0 skips) to 9.8% (3+), largely for this reason. Add a note in the hypothesis or the readout; a cleaner field would be the skip count over Antes 1-2 only.
3. **The real-games test does not pin tag or voucher identity** (`tests/test_v3_eval.py`, `test_readout_on_real_games`). It checks only `startswith("tag_")` and `startswith("v_")`. My scratch run confirmed the code is right anyway: the recorded tag appeared in the `tags` area after the step (coupon, double, uncommon), the economy tag paid +$4, the boss tag was used up at once, and a Hieroglyph chosen through the lookup really dropped the ante to 0. Fix: for tags that are not used up at once, assert the recorded tag appears in `raw["tags"]` after the step.
4. **Tag and voucher keys exist only in new outputs.** v3.0's and Ablation A's outputs lack `SkipBlind/<tag>` and `RedeemVoucher/<key>`. A Hieroglyph or Petroglyph rate for A2 against A therefore needs A's finals re-evaluated with this evaluator.
5. **The evaluator check must compare the old keys only.** The supervisor's v3.0 reproduce check (`supervisor_v3a2.sh:97-100`) only runs the evaluation; a whole-file diff of `summary.json` or `results.json` will differ by design. Compare the 13 Dec point's own keys.

### What I checked
- Read the full diff and ran the branch's tests from a scratch extract. With py-v3a2, `test_v3_eval.py` passed, `test_readout_on_real_games` included; `test_v3_trainer.py` and `test_v3_ao1.py` were skipped whole, because py-v3a2 has no `balatro_native` yet. With py-v3, the three files gave 64 passed and 2 skipped.
- `prelaunch_check.sh` exits 5 on the skip, so a missing native build cannot pass silently.
- Engine enum: SkipBlind = 3 and RedeemVoucher = 12 in both setups.
- Re-summarised `jobs/v3/run/eval/v3_0_30M_dev` without writing anything: 0 differences on the old keys.
- Play identity: the same driver over 30 deals, with skips and vouchers, gave the same hash of rows, blind streams and actions under the base and branch wrappers.
- Skip tags: an engine check of state and tag before and after each skip. Voucher index: the jackdaw source documents it. Hieroglyph: a driver run that redeems it.
- Recipe: parsed `ABLATION_A2` against v3.0's manifest. The only other difference, `honest_menu`, comes from `--discard-menu` at `train_ppo_baseline.py:972` and is the same for both.

### What I could not check
A real trained model on the v3 observation route (the play-identity check used the driver with `V2_ARGS`); voucher targets other than index 0; the author's 269 passed / 1 skipped / 2 failed count over all `test_v3_*.py` files.

**Score: 8.5/10, ready to merge and use for A2.** It would rise to 9.5 with the ante ≥ 1 filter on distinct blinds, a caveat on `win_rate_by_skips`, and a tag-identity assert in the real-games test. None of these needs to hold up the launch.
