VERDICT: DISAGREE

| Round 1 finding | Status in v2 |
|---|---|
| 1. Replay identity | Resolved for the Linux-only reading. Mac parity remains descriptive. |
| 2. Passive capture and resume | Resolved in design. Match regenerated sidecars to the records they came from. See 5. |
| 3. Round start | Resolved by engine stepping. Check the scheduled blind against the played blind. See 5. |
| 4. Round transitions | Partly resolved. The engine carries state, but the policy can see an unresolved scoring roll. See 1. |
| 5. Public information | Partly resolved. Fresh seeds remove the live RNG. Tied public keys can still retain live order. See 1 and 4. |
| 6. Observed board and alternatives | Partly resolved. The contrasts are listed, but the decision cohort and reference remain open. See 2. |
| 7. Sampling noise | Partly resolved. Separate banks and removal of the summed bound address selection bias. Threshold uncertainty remains. See 3. |
| 8. Budget | Partly resolved. Replay arithmetic checks out. The analysis budget uses the wrong work counts. See 6. |
| 9. Operations | Resolved in design, subject to freezing the wider spent-deal scope and launch pins. See 7. |

1. **BLOCKING. The preview sees the scoring roll it will get if it plays.** Jackdaw 0.2.3's
   `preview_play` clones the exact sample state, plays the hand and returns its score. The selected
   action then consumes the same RNG on the sample. On one made-up Misprint hand, replacing the
   RNG alone changed the best preview from 588 to 84 chips. The subsequent play matched the preview
   under both seeds. With 400 chips needed and four hands left, §3.3 plays at 588 and discards at 84.
   Misprint was present on 23 of 119 resource-boss entry boards in the committed Mac slice. The bias
   can affect both M1 and the ranking of a trade that adds or removes a stochastic joker. The RNG is
   synthetic, so the preview does not reveal the real replay's roll. Give the scoring preview a
   separate decision-indexed RNG, shared across combos. Keep the round RNG for the action that gets
   stepped. Test the action choice on a fixed visible state when only the round's hidden RNG changes.
   The stated face-down stratum remains an optimistic diagnostic outside the resource gate.
   [Installed game.py:334](/home/lostcase/.cache/jdvenvs/py-rust023/lib/python3.13/site-packages/jackdaw/core/game.py:334) · [Misprint roll](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/joker/batch_b.rs:110) · [Plan §3](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:39) · [Mac blind entries](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/shop13c_s1+ov2+shopLH2RAOa4/blinds.csv.gz:1)

2. **BLOCKING. Freeze the §7 cohort, comparator and outcomes.** M1 says every observed exit, but §8
   budgets exits with a candidate or a free slot. The Mac records join 2,953 R exits to 2,953 blind
   entries. Only 1,676 exits meet the stated R-pair or free-slot filter. Filtering can change the AUC
   and the opportunity share. Keep all resource encounters for M1 and its F5 comparison, including
   exits without an offer. Define the resource AUC aggregation and whether 0.75 is an absolute floor
   or also requires a margin versus F5. Refitting the §F5 code by boss and deal fold on the 450 Mac
   deals gave Water 0.777, Needle 0.606 and Wall 0.727. The 150-deal Needle fit failed in one fold.
   Freeze the exact reserve and set whose gain governs §7, and use the observed R policy as the gate's
   reference if the question is whether to replace R. Use all matched resource encounters as the
   denominator. Count empty candidate sets as no opportunity and failures as unknown. Specify the
   intermediate AUC and uncertain-coverage cases as inconclusive. Even high M1 AUC validates
   prediction on observed boards. A sparse M3 result supports a null for this selector and policy,
   with adequate coverage, over the candidate sets it evaluated.
   [Plan §6–8](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:84) · [F5 fit](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts/records_facts.py:255) · [Mac exit records](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/shop13c_s1+ov2+shopLH2RAOa4/rao_log.csv:1)

3. **BLOCKING. Size and interpret confirmation around the thresholds.** For a paired clear difference
   in {-1, 0, 1}, its mean has variance `(q - delta²) / n`, where `q` is the discordant fraction and
   `delta` is the gain. The plan's trigger is backwards for precision. Larger discordance needs
   more samples at a fixed precision. At 128 draws, even `q=0.25` and `delta=0.05` give a standard
   error of about 0.044. A confirmation point estimate can cross 0.10 through noise. The deal
   bootstrap alone holds the bank fixed even though the same sample seeds recur across exits.
   Freeze tie handling, a precision rule based on paired outcomes, and the handling of unresolved
   gains around the gates. Resample confirmation seed indices jointly across exits and contrasts,
   in addition to the deal bootstrap, or use a second fixed confirmation bank as a sensitivity
   check. Apply the decision rule to the resulting opportunity-share interval. Keep selection
   fixed during confirmation. For a random-effect trade, rebuild the trade separately per sample
   seed in each bank. Give a refused trade a prespecified fallback, or report it as unsupported
   with its denominator. Dropping only the failed draws measures a different conditional effect.
   [Plan §4 and §7](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:66) · [Pre-flight checks](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:346) · [Invisible Joker sale](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/joker/batch_e.rs:127)

4. **NON-BLOCKING. Canonicalize ties before shuffling.** `pool_of` sorts stably by `public_key`, which
   omits `played_this_ante`. The Pillar reads that flag. On a made-up duplicate with one played copy,
   reversing the raw deck alone changed whether the drawn 4 of Hearts was debuffed with seed
   `R24TIE10`. The wheel sorts by reassigned sort ID before shuffling, so the probe's extra
   permutation cannot fix a tie. Use the existing `pillar_pool` tie-break for that flag, keep public
   distinctions used by scoring or explicitly normalize private fields, and add the tied-copy case
   to the order-invariance test. Assert R's empty hand, discard, play and pending-deck invariants
   before replacing the deck. The Pillar does not enter §7's resource group.
   [Pool and invariants](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:207) · [Pillar pool](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:905) · [Public key](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/public_view.py:116) · [Engine shuffle](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/area.rs:1033)

5. **NON-BLOCKING. Check entry against the matching recorded blind.** The wheel probe reproduced
   Needle, Water and Wall. Adding two bonus hands and one bonus discard gave entry budgets of
   3/5, 6/0 and 6/5 respectively. The engine reads the preserved resets and bonuses, runs the
   setting-blind jokers and keeps redeemed voucher effects. `NextRound` can also apply a held
   tag that opens a pack or rerolls the boss. The fresh RNG resamples Hook and Wheel effects,
   while a Boss Tag can change the target blind itself. The committed Mac exits all entered in
   two steps after R and AO, so there is no intervening player action in that slice.
   Apply AO to the no-trade board and reconstruct or passively capture the actual post-R/AO shop
   state. On Linux join by deal and `blinds_done + 1`, then verify step, ante, slot, key, target
   and entry resources. Flag divergence and exclude unmatched outcomes from M1. Keep a recovered
   sidecar with its own replay record unless the original non-timing record agrees. Count saves
   by Mr. Bones separately because `round_eval` also admits sub-target clears.
   [Round setup](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/flow.rs:87) · [Blind-select tags](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/tags.rs:179) · [Blind RNG](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/blind.rs:359) · [Recorder join fields](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/blind_recorder.py:126) · [R then AO](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_scripted_shop.py:1419) · [Mr. Bones](/home/lostcase/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src/joker/batch_d.rs:773)

6. **NON-BLOCKING. Project analysis from distinct boards and actual hand sizes.** The replay is
   4.4 hours at 280 worker-seconds per deal and eight busy workers, before chunk tails. The
   analysis's 4.7 hours fits its assumed 1,500 exits at 90 worker-seconds. The Mac log has
   2,414 exits with any joker offer, before filtering the wide set for legality and cash.
   Each reserve can select different winners for the two scores, so four confirmation boards
   is an assumption. The wheel probe took 0.023–0.044 seconds per no-joker sample. Its timings
   leave the full-board assumption unverified, and all-combo cost grows with hand size.
   Project from replay counts and smoke timings sliced by hand size, boss and bank size.
   Deduplicate identical boards. Budget disk for checkpoints, merged output, sidecars and
   compression together. If the cap binds, keep the entire resource cohort and freeze a
   deal-independent sampling rule for the other exits before inspecting their gains.
   [Plan §8](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:108) · [Probe loop](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/probe/engine_round_probe.py:84) · [Panel outputs](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:333)

7. **NON-BLOCKING. Freeze the scope amendment and full launch identity.** The original answer
   recorded 150 deals. The Mac run records cover all 450 exactly once for the same copy and
   arm, including 52 resource-boss losses versus 15. Widening uses the same reference and
   only spent deals. Record the amendment in the council freeze. Enforce the narrow deal and
   arm allowlist on fresh and gap-recovery jobs before the production flag opens its larger
   block. Assert the full wheel and model hashes, log panel identity and dependency versions
   with the pushed revision. The local backup file for shop19 has the plan's model hash.
   [Owner answers](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/owner_questions.md:17) · [Mac run records](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/shop13c_s1+ov2+shopLH2RAOa4/runs.csv:1) · [Stage guard](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_scripted_shop.py:152) · [Official wheel pin](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/balatro_wrappers.py:434) · [Backup hash manifest](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/disk/backup/mac_only.sha256:165)
