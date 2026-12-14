# A2 council step 2 (the `v3-a2` diff: evaluator fields and ABLATION_A2): GPT-6.3 Astra, reasoning high, 14 Dec 2026

Saved by the coordinator from the delegate's final message; local paths shortened. Reviewed `git diff 5fad5af3
origin/v3-a2` (8bf74223, 6d8e486b). Coordinator's checks: `notes/decisions/v3/ablation_a2/council.md`.

1. **Pass.** Skip slots and awarded tags, voucher keys, distinct blinds and skip buckets match the engine and the stated definitions.
2. **Pass.** The diff preserves agent decisions, deals, AO1 and existing metrics. Both historical panels reproduced exactly.
3. **Pass.** A2 changes only gamma to 0.99, GAE lambda to 0.95 and the run name. The v3 reward stays.
4. **Pass with gaps.** The tests exercise real behavior, but some incorrect tag and voucher assignments would still pass.

## Blockers

None. I recommend merging `6d8e486b` for A2.

## Other findings, ranked

1. **Mixed-version checkpoints can understate tag and voucher rates.** `v3_eval.py:334-366` divides the new breakdowns by every mechanics row, including older rows that lack those fields. Existing checkpoint identity permits that mixture. Use a fresh output directory for A2. Longer term, report coverage or suppress the breakdown when coverage is incomplete.
2. **The real-game test checks key prefixes, not exact identities.** `test_v3_eval.py:440-446` would accept a wrong but valid tag or voucher. Compare against the independent pre-step `blind_on_deck` and targeted voucher, including a nonzero voucher index.
3. **The synthetic test stops at three skips.** `test_v3_eval.py:139-155` should include a four-skip game to protect the `3+` boundary.

## Verification

- Traced Jackdaw `cb107f4` through blind selection, skipping, tag assignment, voucher indexing and snapshot conversion. Legal skips have one selectable Small or Big blind. The engine awards that slot's pre-step tag.
- Recomputed summaries from 6,000 saved games across v3.0 and Ablation A. Every prior key matched the base before rounding and the saved summaries after rounding. Independent blind-index counts confirmed that A's distinct metric removed 3,109 repeated beaten slots.
- Ran the new synthetic readout and recipe assertions in memory. Checked all three A2 argument lists against their historical v3.0 manifests. A separate synthetic capture correctly identified a Big-blind tag and the second voucher.
- Confirmed `py-v3` points to the `e89087c3` job build and its native module SHA-256 matches the historical manifest. Both engine fixes postdate that build. I did not independently reproduce the two reported pytest failures, run the full suite, or launch training or evaluation.

**9/10 for merge and A2 readiness.** Exact identity assertions, explicit mixed-version coverage handling and a clean check against the rebuilt native module would raise it to 10.
