VERDICT: DISAGREE

1. **BLOCKING — Pin the replay and make identity a gate.** The original launch was at `faf52f4e` with the Mac arm64
   wheel. The Linux wheel has a different hash. The model hash prefix, arm and environment variable in the draft do
   not pin the environment. Equal blinds beaten and equal selected R outcomes can coexist with different hand
   actions, shop boards or boss outcomes. Use the existing panel stack and pin the full model hash, official
   Linux wheel and module hash, source revision and dependency versions. Compare the non-platform identity to
   E21_B, including the observation flags and LH/AO/R configs. For all 150 deals compare the ordered non-timing
   R, AO, LH, shop-event, blind, hand and game-end records, including step accounting and R sale/buy hashes where
   present. Use explicit numeric precision rules consistent with the saved records. On divergence, record the
   first differing field and stop the shop21 identity claim. Freeze any Linux-only fallback with its own
   reference labels and separate reporting before using it for a decision. The committed logs support
   recorded-stream equivalence. Full trace equivalence is a separate check on Linux.
   [status.txt:1](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop21/results/stageB/status.txt:1) · [pins_B.txt:1](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop21/results/stageB/pins_B.txt:1) · [shop22_plan.md:188](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop22_plan.md:188) · [rust_shop_panel.py:191](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:191) · [rust_shop_panel.py:487](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:487)

2. **BLOCKING — Make capture passive, worker-local and resumable by deal.** The ordinary shop loop already reads
   the same memoized snapshot before calling R. Capture a detached copy and reuse the sellable/hidden/Stone
   values computed by `fire` where possible. The isolation tuple covers the game hash, menu RNG and global
   generators, plus selected wrapper counters. It omits the base step count, cap and scripted flag that R's
   executor checks. Assert those and action-table/mask equivalence around capture. Fit wrapped versus unwrapped
   full Linux action/state-hash traces into the one final smoke on a spent deal with a swap. The committed R
   log has no swaps on 952000–952001 and a swap on 952003. Use the existing trace hook and compare non-timing
   outputs. The panel uses a process pool with one job for a single cell at default `--chunks 1`, and resume
   skips cached games without calling R. Install the hook explicitly inside each worker, freeze multiple
   chunks, and checkpoint exit dumps with the completed deal record, or use atomically committed per-deal
   sidecars verified on resume. Assert one dump per ordered R firing, with no partial-game duplicates or row-only
   resumes. Require an exact deal/arm allowlist in the replay driver and use a new output directory.
   [rust_shop_state.py:321](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_state.py:321) · [rust_scripted_shop.py:1175](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_scripted_shop.py:1175) · [rust_scripted_shop.py:1429](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_scripted_shop.py:1429) · [rust_scripted_shop.py:1532](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_scripted_shop.py:1532) · [replacement_rule.py:565](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:565) · [rust_shop_panel.py:279](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:279) · [rust_shop_panel.py:346](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:346) · [rust_shop_panel.py:649](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:649) · [rao_log.csv:1](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/shop13c_s1+ov2+shopLH2RAOa4/rao_log.csv:1)

3. **BLOCKING — Rebuild each candidate's round start.** The shop snapshot is sufficient for R's existing pre-flight
   and for reading the displayed boss. After a Boss, the ante advances and cash-out resets the choices before the
   shop opens. Use that new ante without incrementing it again. Derive the next scheduled slot from blind states
   (first unfinished Small/Big, else Boss), then compute the key and target with both scaling fields. Compare
   slot/key/target and entry resources against the recorder for the unchanged actual board where the scheduled
   blind is played. Join using `blind_no = blinds_done + 1`, then check ante/slot/key and flag skips/rerolls.
   `blinds_done` counts recorder rows, so its modulo is unsafe for slot inference. For H/D use each post-trade
   board's resets **and** round bonuses, then apply blind and setting-blind effects. Needle subtracts
   `rr.hands - 1` from the current budget, Water removes available discards, and Chicot can restore resources or
   halve Wall's target. Burglar changes both budgets on blind selection and can be copied. The 150 recorded games
   have the nominal resources on all 40 observed Water/Needle/Wall entries. That check cannot validate wide-set
   counterfactuals. Use a sanitized round-start builder or mark unsupported interactions explicitly, with counts.
   Use one Wall target path through `boss_target`. Where modeling ends at target/resources, label those boss rows
   as neutral-play estimates, with the three resource bosses separate from other bosses.
   [facts.md:22](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop22/facts/facts.md:22) · [rust_shop_state.py:206](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_state.py:206) · [owner_habits_rule.py:358](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/owner_habits_rule.py:358) · [blind_recorder.py:126](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/blind_recorder.py:126) · [select.rs:28](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/select.rs:28) · [flow.rs:92](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/flow.rs:92) · [blind.rs:105](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/blind.rs:105) · [blind.rs:457](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/blind.rs:457) · [batch_d.rs:168](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/joker/batch_d.rs:168) · [batch_d.rs:269](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/joker/batch_d.rs:269)

4. **BLOCKING — Specify the round transitions and isolate approximation bias.** R's `ShopBoard.best` returns only
   a total. Its board resets chips and counters to round-start values, pads back the shop deck count, clears
   discards and installs a neutral Small Blind. A wrapper loop alone would keep Banner at full discards under
   Water, miss Acrobat's final-hand trigger and score Blue Joker against the wrong remaining deck. The stated
   Needle test is only valid at zero usable discards or with discards disabled. Define a deterministic winner
   and discard rule using only the visible sample hand (which cards are kept, tie-breaks, no legal discard),
   retain unplayed cards, refill only vacated slots from a full permutation without replacement, and define
   exhaustion. Pass through true within-round chips, counters, zone membership and deck size. Use a synthetic
   RNG stream that advances across realized actions, and test a resource-sensitive score against one engine
   transition with synthetic state. Prefer stepping the selected action on that sample's copy for carry-over.
   If carry-over stays frozen, report state-sensitive versus supported boards separately and run a bounded
   second-policy/stateful sensitivity check on the same stored exits. `BoardSequence.play` is an existing example
   of previewing combos, stepping the winner and carrying state. `structural_combos_v2` also ignores some
   enablers admitted by the wide set (Four Fingers, Shortcut and Smeared). Show coverage or use appropriate
   candidates in those strata. A null on a weak discard policy or unsupported boards is inconclusive.
   [rust_score.py:991](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_score.py:991) · [rust_score.py:1396](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_score.py:1396) · [lookahead_hand_rule.py:312](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/lookahead_hand_rule.py:312) · [lookahead_hand_rule.py:373](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/lookahead_hand_rule.py:373) · [replacement_rule.py:121](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:121) · [hand_combos.py:24](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/hand_combos.py:24) · [batch_b.rs:97](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/joker/batch_b.rs:97) · [batch_b.rs:139](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/joker/batch_b.rs:139) · [batch_b.rs:171](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/joker/batch_b.rs:171)

5. **BLOCKING — Enforce the public view before any counterfactual step.** Sorting R's scrubbed pool and permuting
   it avoids directly drawing from the real deck order for typical R boards. The gzip still contains the entire
   snapshot. Wide pre-flight uses that snapshot verbatim, including RNG streams. Selling a mature Invisible
   Joker, for example, can use the live RNG to choose its copied joker before the scoring board seeds NOPEEK.
   Either model such outcomes from independently seeded public draws or count those moves as unsupported.
   Gate hidden jokers for all sets, keep the Stone exclusions where the preview needs the hidden identity, and
   never expose simulated face-down identities to selection if those effects are modeled. Label face-down bosses
   as effects omitted otherwise. Canonicalize ties in the scrubbed pool if retained fields affect scores, and
   check invariance to shuffling the raw deck and replacing its RNG/private fields. Use fixed analysis seeds
   independent of deal values for the new scorer, with the same sample bank across boards and targets. Keep
   R's deal-seeded estimator unchanged for its baseline check. Use post-trade public composition for candidates
   that change it, or report those interventions as unsupported.
   [replacement_rule.py:207](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:207) · [replacement_rule.py:265](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:265) · [replacement_rule.py:346](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:346) · [replacement_rule.py:411](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:411) · [lookahead_hand_rule.py:215](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/lookahead_hand_rule.py:215) · [public_view.py:116](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/public_view.py:116) · [public_view.py:171](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/public_view.py:171) · [batch_e.rs:123](/home/lostcase/.cache/jdrust/src/crates/jackdaw-core/src/joker/batch_e.rs:123)

6. **BLOCKING — Separate the observed board and the action alternatives.** The dump precedes R and AO. In this
   slice 53 of 961 R firings swapped, so pre-R is the no-trade board and the observed next blind starts from
   the post-R/AO route (subject to blind entry effects). For M1, score the actual outgoing board for the
   immediate scheduled blind, and the Boss at position 2. Report earlier boss scores separately as forecasts
   conditional on reaching the same boss, with intervening shops and changes, and count non-reach separately.
   Compare AUC/Brier with the base rate and a preceding-blind predictor on the same deals and eligible positions.
   F5 used the preceding Small/Big only at position 2, the larger three-copy set, and deal-fold fitting.
   For M2, separate raw mean-score ranking from R's actual passing decision, account for tied clear fractions
   and exclude or mark sets with fewer than two distinct ranks. For M3, report gains over no trade **and** over
   deployed R's trade/abstention; compare the one-hand and clear criteria on the same wide set to separate
   widening from scoring. Show candidate coverage, reserve and buy-only strata, and gains on lost and won blind
   rows. Implement a buy-only pre-flight with legality and cash/board checks. R's `preflight` always sells first.
   [replacement_rule.py:346](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:346) · [replacement_rule.py:494](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:494) · [rust_scripted_shop.py:1419](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_scripted_shop.py:1419) · [rust_scripted_shop.py:1460](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_scripted_shop.py:1460) · [blind_recorder.py:126](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/blind_recorder.py:126) · [facts.md:76](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts/facts.md:76) · [rao_log.csv:1](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/shop13c_s1+ov2+shopLH2RAOa4/rao_log.csv:1)

7. **BLOCKING — Confirm gains on independent samples and drop the extra-clears bound.** With 32 draws,
   probabilities move by 1/32 and the standard error of a single probability can reach 0.088. Pairing helps
   differences but its benefit depends on how often the boards differ. Picking the maximum across candidates
   and measuring its gain on those same draws can create opportunities from noise. Freeze a paired selection
   bank and an independent, larger confirmation bank for selected moves and references, with a modest pilot to
   size the latter. Report discordant sample counts, tie/saturation rates, failure denominators and uncertainty
   grouped by deal. M3's sum across exits double-counts the same future boss and ignores intervening survival
   and board changes. Drop the bound claim. Report unique deal/ante coverage among resource-boss losses, direct
   pre-boss opportunities, and whether the selected move also harms the immediate Small/Big. Give the advisor
   a decision rubric covering confirmed, sparse/unsupported and clearly small opportunities.
   [facts2_plan.md:50](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:50) · [facts2_plan.md:58](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:58) · [facts.md:70](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts/facts.md:70)

8. **NON-BLOCKING — Rebudget from the exact slice and the one final smoke.** The committed R CSV gives 961 exits
   and at most 12 logged pairs per exit in this slice, with free-slot exits counted before R enumerates pairs.
   The draft's 5 seconds per exit is plausible arithmetic for its assumed action count and R's proxy timing.
   It excludes new round setup, verification passes and extra samples, and a wide buy can exceed four hands.
   The 1.5-hour replay is consistent with the handoff's Linux history given eight active chunks. Measure from
   smoke bytes and seconds, including both checkpoints and merged results, gzip sidecars, analysis output,
   temporary compression space, model and worktree. The tracked tree at the requested head is 3.93 GB
   (3.66 GiB) in Git blob bytes. Use the measured worker cap from `machine.py` and report timing tails and the
   projected total before committing to the full analysis.
   [facts2_plan.md:65](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts2_plan.md:65) · [facts.md:105](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/facts/facts.md:105) · [handoff.md:28](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/handoff.md:28) · [machine.py:86](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/machine.py:86) · [finalize_panel.py:1](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/finalize_panel.py:1)

9. **NON-BLOCKING — Make the operational record explicit.** The owner approved spent deals 952000–952149 and the
   single Linux copy. The guard allows the larger Stage B block, so narrow it at entry; reuse the established
   production flag path for the exact arm and keep all output under this facts job. Use the Linux worktree
   precedent, verified model copy and retention manifest. Pin the actual Linux env path, since the current
   AGENTS setup and the prior Linux job name different paths. Run the minimum unit checks once at final code
   (the standing list names the Mac for unit tests) and combine the parity, snapshot rebuild, entry resource
   checks and timing probe in one spent-deal smoke. Compare `mean_old` only where it exists (492 of 961 rows
   here), and test the pre-flight board or best pair there as well. Use 150 once-each rows and check zero
   masked actions, dead ends and truncations. Log the frozen scope, launch, completion wake, and close-out
   for the long replay/readout units. Verify/checksum archive copies and document dump retention with explicit
   file lists. Finalization unlinks uncompressed files after validation, so account for it in the owner's
   deletion approval, along with any worktree removal. No new panel or site result follows from the facts pass.
   [owner_questions.md:17](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round24/owner_questions.md:17) · [rust_shop_panel.py:614](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/rust_shop_panel.py:614) · [AGENTS.md:49](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/AGENTS.md:49) · [AGENTS.md:99](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/AGENTS.md:99) · [shop22_plan.md:181](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop22_plan.md:181) · [minimum_tests.md:3](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/minimum_tests.md:3) · [campaign_protocol.md:24](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/campaign_protocol.md:24) · [campaign_protocol.md:71](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/campaign_protocol.md:71) · [finalize_panel.py:68](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/finalize_panel.py:68)

Evidence checked with source reads, a Git diff against the Mac launch head, and a read-only CSV count for the
authorized slice. Cross-platform equality and actual simulator timings remain unmeasured in this review.
