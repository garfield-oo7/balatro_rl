VERDICT: DISAGREE

| Round 2 finding | Status in v3 |
|---|---|
| 1. Preview sees the roll used by the round | Resolved in plan and core. Mid-round snapshot checks also passed. |
| 2. Freeze the cohort, comparator and outcomes | Partly resolved. Pooled AUC, reserve and reference are explicit. Failed joins and the observed-board check can still change the reading. See 1. |
| 3. Confirmation and threshold uncertainty | Partly resolved. The paired SE, separate banks, fixed selection and joint resampling are specified. The draft gives confirmation priority over the unresolved band. See 2 and 4. |
| 4. Canonicalize deck ties | Resolved for the reported Pillar flag. The core asserts the shop invariants before sorting. |
| 5. Verify entry and recovery | Partly resolved. AO and Mr. Bones are modeled. The draft checks the no-trade entry and the replay verifier accepts unrelated sidecars. See 1 and 5. |
| 6. Project the budget | Resolved in plan. Measure on the final smoke and retain the full resource cohort if subsampling. |
| 7. Freeze the spent scope and identity | Spent range and arm enforced on the replay CLI. Log the amendment and enforce the full launch pins before reset. See 7. |

Reviewed v3 at `f39d04b93` and the analysis and capture draft committed during review at `743221f7f`. The four focused tests passed. Made-up
snapshots round-tripped at the first and later hand decisions with only the RNG and run seed changed. Preview left the rollout state hash
untouched. The engine requires both seed fields to agree. On a made-up Invisible Joker sale the copied joker varied across seeds, while the
shuffle stream matched the paired no-trade sample. Pairing is by seed even when a move changes the board or how many cards are drawn. No replay
or panel ran.
[round24_clear.py:39](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_clear.py:39) · [round24_clear.py:115](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_clear.py:115) · [test_round24_clear.py:67](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/tests/test_round24_clear.py:67)

1. **BLOCKING — Freeze the denominator before checking the modeled entry.** The plan says failures contribute to both bounds and also excludes
   unmatched rows from the cohort. The draft drops fatal and unmatched rows before computing the share and drops missing observed predictions
   before computing AUC. Its sole entry record comes from the first **no-trade selection** draw. It checks key, target and hand/discard counts,
   so an observed R swap with different entry resources can be dropped even if it is correct, and a wrong observed joker board can pass. Over the
   Mac records, all 119 resource entries join to an R firing and enter two steps after the end of AO. Build the Linux cohort from the recorder
   and R/AO logs before matching predictions. Validate the **observed** sample entry against deal, blind number, step, ante, slot, key, target,
   dollars, hands and discards, plus the full ordered recorder joker board. Treat entry drift or missing data as unknown on that fixed
   denominator. Display complete-case AUC and require the 0.70 floor to hold with missing scores bounded, or return inconclusive when the floor
   cannot be established. Candidate-induced resource effects on the same scheduled blind remain part of the contrast.
   [Plan §5](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:86) · [Plan §7](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:113) · [Plan §10](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:179) · [round24_analyze.py:101](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:101) · [round24_analyze.py:212](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:212) · [blind_recorder.py:126](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/blind_recorder.py:126) · [Mac entries](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/shop13c_s1+ov2+shopLH2RAOa4/blinds.csv.gz)

2. **BLOCKING — Apply the unresolved band before the positive-gain check.** In a synthetic bank of 32 wins unique to the alternative and 224
   ties, gain is 0.125 and SE is 0.02071. The draft returns confirmed even though 0.10 is within 2 SE. That increases the governing point share
   and its lower interval. For §7, check `abs(gain - 0.10) <= 2*SE` first, both on the original bank and in each bootstrap replicate. Hold the
   elected move fixed. Use the 2.5th percentile of confirmed-only shares and the 97.5th percentile of shares including unresolved and unknown
   cases, with truly empty sets counted zero at both ends. Bank A governs, bank B is descriptive, and the draft's final `else` correctly covers
   equality and undefined AUC. Spell out that same rule in the freeze.
   [Plan §4](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:74) · [round24_analyze.py:264](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:264) · [round24_analyze.py:297](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:297)

3. **BLOCKING — Enumerate the frozen wide set at free-slot exits.** The `continue` after the buy-only branch skips all sell/buy alternatives when
   a slot is open, including when the buy-only move fails affordability or the $25 reserve but a sale would fund it. A made-up free-slot shop
   admitted a legal Invisible Joker sale followed by a buy, while the core returned only a buy. Nine of 119 committed Mac resource entries follow
   a free-slot exit with an offer and held jokers, so this is a live stratum for the gate. Enumerate buys and sales independently, keep R's
   free-slot abstention, let preflight establish whether a sale opens enough capacity, and enforce the exact post-buy cash and $0/$25 floors.
   [Plan §5](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:91) · [round24_clear.py:145](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_clear.py:145) · [round24_clear.py:170](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_clear.py:170) · [round24_analyze.py:112](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:112) · [Mac R log](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/shop13c_s1+ov2+shopLH2RAOa4/rao_log.csv:1)

4. **BLOCKING — Preserve the specified selector when there are ties or failures.** The draft ranks clear-rate ties by indices alone and can
   choose a move with a failed selection bank via its `-1.0` default. A gate set with all preflights marked error becomes empty and counts as
   known zero. Freeze how unlogged one-hand means enter ties, use that tiebreak, and classify a set whose winner cannot be determined as unknown.
   A verified legal refusal may use the planned same-seed no-trade fallback. An unexpected exception or a failed observed-board reconstruction is
   unknown. Reuse scores only for the same move or equivalent sample transitions, since one feasibility seed's joker tuple omits cash, editions
   and other state and does not establish equivalence for a stochastic move.
   [Plan §4](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:74) · [round24_analyze.py:67](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:67) · [round24_analyze.py:89](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:89) · [round24_analyze.py:299](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:299) · [round24_clear.py:115](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_clear.py:115) · [replacement_rule.py:368](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:368)

5. **BLOCKING — Bind sidecars to the records from the same replay.** The verifier returned success against an in-memory fixture declaring 450
   deals with duplicate result rows for one deal, the wrong agent and arm, and a sidecar with a different deal and buy hash. The ordered triples
   it checks were identical. The analysis then globs all sidecars and trusts an existing analysis row keyed only by deal and step. Validate exact
   requested coverage once each and arm/model identity, then each sidecar's deal, complete non-timing R rows and snapshot schema. For gap
   recovery, compare the recovered deal's full non-timing record to the original before merging its sidecar, or replace the sidecar and its
   replay record as a pair. Feed only that verified set to analysis and bind analysis resume to those inputs and the analysis revision.
   [Plan §2](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:23) · [round24_replay.py:104](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_replay.py:104) · [rust_shop_panel.py:683](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:683) · [round24_analyze.py:35](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:35) · [round24_analyze.py:152](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:152)

6. **NON-BLOCKING — Finish the descriptive metrics and legal-round handling.** M2 tests distinct rates over all moves, compares against an R log
   row that prioritizes passing pairs, and omits its separate pass/no-pass contrast. Restrict the ranking to R-set moves and compute raw one-hand
   means for each. Complete the F5 refit, boss strata and M3 thresholds, references and coverage in §6. Restrict play and discard combos to legal
   ones for the Bell, where the engine requires the forced card, and record unexpected terminal phases as unsupported. The Bell is outside the
   resource gate.
   [Plan §6](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:96) · [round24_analyze.py:273](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_analyze.py:273) · [replacement_rule.py:494](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:494) · [round24_clear.py:75](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_clear.py:75) · [Engine action validation](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/action.rs:330)

7. **NON-BLOCKING — Keep the replay smoke and launch pins.** The CLI pins copy and arm and checks both range endpoints before the panel sets
   Stage B. The worker wrapper checks each played seed before reset and adds no decision or engine step. The base mask read returns a copy and
   the original R call reads the same cached snapshot. The isolation assertion compares table length only. Compare actual table entries there and
   retain the wrapped/unwrapped action and state-hash smoke. Assert the complete model and wheel hashes, require the model's training manifest
   and use a new output for the first launch. Mac identity remains descriptive.
   [round24_replay.py:41](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_replay.py:41) · [round24_replay.py:80](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_replay.py:80) · [round24_replay.py:127](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/round24_replay.py:127) · [Installed action mask](/home/lostcase/.cache/jdvenvs/py-rust023/lib/python3.13/site-packages/jackdaw/env/gymnasium_wrapper.py:391) · [rust_shop_panel.py:153](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:153) · [Plan §8](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:142)
