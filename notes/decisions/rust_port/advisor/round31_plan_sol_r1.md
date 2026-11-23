DISAGREE

## Blocking items

### 1. F2 has to prove coverage of eligible calls and bind the control fills

A routed LH v2 step-aside returns `None` and writes no decision row. An LHF step-aside writes an aside row without the candidate fields. Those calls cannot trigger LD, so the screen can still work. Also, the controller passes the index returned by `choose` to `note`, which derives `lh_type`, `lh_targets`, and `changed` from that index. Saving `last_options` and the other listed fields alone does not preserve the control-side row on an LD action.

Replace F2 and add the same logging requirement to §2:

> Each routed call whose baseline result is a PlayHand or Discard index writes exactly one baseline decision row at its pre-action step. A baseline step-aside is ineligible for LD whether it writes a row or returns without one. Log the saved baseline index `out` in the baseline row, and log the actual LD action separately. LD can replace a baseline PlayHand only if that row has positive `discards_left`, one hand left, an exact all-zero search and the plain-path markers, and the legal-discard and bound guards pass. Check that the logged zero includes every exact search zero on both paths. Code-read the routing and record fixture assertions for both responding paths, both step-aside paths, and a changed LD action. Validate the required archive row fields before applying the screen. Stop if any check fails.
>
> For each control fill, require pinned Round 29 provenance and verify that the archived game encounters no LHF F blind by `round29_check.eligible`. With the same initial state, models, policy settings and action table, the full LHF control and LH fill then take the same actions by induction: LHF delegates outside F and neither reaches a first F decision. LD's first divergence would likewise require an earlier baseline decision row satisfying the archive predicate. The absence of that row permits a zero pair. F6 and the pilot screen checks validate this argument on the played and fill references.

### 2. The prefix check needs an LD cut and two explicit comparison modes

`round29_check.prefix_failures` cuts at a changed F row, requires both games to have an F fight, and demands a Boss blind at the cut. It also drops LHF rows from the compared LH prefix. A direct reuse can reject a valid LD action in a Small or Big Blind or check the wrong prefix. The Round 30 equality wrapper has extra DC-specific behavior. It does not provide a generic identity normalization. The archive has no per-step trace or trigger-state hash.

Replace the equality rule in F6 and stops 2–4, 6–8 in §4 with the following. In §7, replace direct reuse of `prefix_failures` with reuse of its comparison helpers and add trace recording for smoke and pilot as well as shadow:

> Use a Round 31 archive comparator keyed by copy and deal. Validate full run identities against their own model, engine, observation, AO, RR, LH, LHF, LD configuration and route pins before comparing gameplay. For a played LHF reference, require all common fields and streams, including LHF rows and executed-action rows when recorded. For a validated control fill, allow the absent LHF identity block and normalize the arm label and zero-only LHF summaries. Require the replay to have zero F activity on the compared prefix, or throughout an end-to-end comparison. Ignore timing and instrumentation fields unavailable in the archive. Retain other common fields, including RR hashes and both recorded hand-event steps on Round 29 Stage B comparisons.
>
> If a replay uses LD, cut the archive prefix at its first executed LD action. Match that cut to exactly one Small, Big or Boss blind by ante, blind key, and entry/end steps. Compare completed blinds, the current blind's entry and all common logged fields before the cut, including hand rows through the pre-action step. At the cut, require the archived terminal candidate and match `step`, `k`, `ante`, `blind_key`, `need`, `hands_left`, `discards_left`, `n_hand`, `n_face_down`, `seeds`, `best_value`, `best_score`, `net_type`, `net_targets`, `lh_type`, `lh_targets`, `changed`, and all present LHF row fields. Compare U to the matching executed control hand at `step + 1` for supported candidates through the cut. Later LD states have no archived control counterpart. Apply the live bound and legality checks to those states.
>
> If a replay executes zero LD actions, including a screen replay, require end-to-end archive equality. A decline before a later LD action still requires prefix equality through that decline. Report each archived clear after a candidate, including Mr. Bones cases and hidden candidates. For F6 overlap, compare the live shadow and pilot traces through the pre-action state at the cut, or end to end if LD never acts. Record all executed actions and state hashes, including scripted shop actions. For all 36 smoke pairs, require exact repeat of LD rows, chosen and executed actions, state hashes and outcomes with timing stripped. Stop on a mismatch. Use the final smoke D and exclusions in the pilot.

The recount found four plain Mr. Bones clears before a later terminal candidate in the same game. As written, stop 7 forbids any later LD action in those games simply because an earlier candidate declined.

### 3. F3 needs a supported domain and an executable test for the exclusion budget

F3(c) demands U at every candidate, even at The Hook, where §2 forbids computing it. One of the 334 archived roll-joker terminal candidates is at The Hook. The archive also cannot identify which candidates held Lucky or Glass cards, so the one-third rule cannot be adjudicated from its flags alone. Observing 200 outcomes and one archived score per state checks the proposed bound, while establishing the bound for future boards requires a source argument about all scoring effects and their interactions.

Replace the F3 pass and failure rules and specify the order at the start of §3:

> Before any LD action, complete F7, F1–F4 and the F6 control-only acceptance, then F5 at the final exclusions. Record the evidence in Stage F. Run F8 only after those checks pass. F8 is the sole Stage F job that can execute LD. Close Stage F and obtain the plan's Stage F review before Stage P.
>
> F3(a–b) passes for a supported class when source inspection establishes that the honest route preserves its relevant scoring inputs and that the high edits bound all effects on the same hand's total, including interactions, and the named forced-roll fixtures find no counterexample. Log the source classes and their exact live predicates. Exclude any class whose bound cannot be established, including missing or nonfinite scores. For the one-third rule, count the union of terminal candidates excluded by F3(a–b), counting each unobserved decision state as possibly excluded unless archive evidence can rule that class out. If that upper count exceeds 415, stop and amend. Record The Hook separately as a planned exclusion.
>
> In F6, account for every archived roll-board terminal candidate and compute U for every supported plain archived candidate that the shadow reaches, including audit comparisons where ranking is skipped for Mr. Bones or no offered discard. A candidate at The Hook or on an excluded board has no finite bound claim and must return the control action with the exclusion reason. Require a one-to-one match for these candidate rows and the recorded control PlayHand at `step + 1` in the same blind. Require U at least that hand's total and equality on supported static boards. Report the coverage of all 334 archived roll-joker candidates, including the one at The Hook, and stop on any uncovered candidate or failed comparison.

This allows the current 467-game shadow list to stand. Stage P's archive checks extend coverage for candidates outside that list and stop on an observed violation. Use the same coverage rule and live guards in the timed smoke.

### 4. Specify the public replacement-pool projection and the handling of a short pile

`player_view_v2` sorts by public key but keeps true sort IDs and the relative order of equal keys. The raw dicts are therefore a poor contract for a new public-only ranker. Drawing `len(discard)` cards without replacement is undefined when the remaining pool is shorter. The plan also needs a fixed order for allocating its deterministic draw stream to candidates.

Replace §2 action item 2 and extend F4(2):

> Build the ranker's draw pool from the sorted multiset of `public_view.public_key` values for the remaining pile. Reconstruct pool cards from the keys with synthetic IDs, using the existing LHF stand-ins or the same public projection. Raw unseen card order, IDs and unrepresented card fields cannot reach the ranker or its scoring board. Visit ranked candidates in lexicographic order of their sorted slot tuples. In each of D draws sample `min(len(discard), len(pool))` keys by position without replacement, keeping the sampled order. Score the retained cards in visible slot order followed by their replacements, using the honest preview, with every 1–5-card combination or best score zero for an empty hand. Keep the card multiset across the scoring board's areas. The ranker models hand replacement only and keeps the other state at the decision snapshot. Use `min(1, best / need)` and average over D draws. Test equal-key permutations and changes to nonpublic fields as well as a short and empty pool.

Keep C2 and the first-largest mask-legal fallback. Their precedence, draw counts, and tie breaks then give one action for every eligible state. The actual engine can draw a different count under The Serpent, which is part of the outcome measured by the pilot.

### 5. Fix the launch contract before freezing

F7's unqualified archive-wheel equality would stop the Linux shadow fallback even with its correct official wheel. F5 needs a reproducible fixture selection and percentile definition. The launcher needs a per-game stop check and a hard deadline. Round 30's shell launcher kills the active process group at the deadline and does not enforce a game-boundary stop. Also, Ante 5 Small and Ante 6 Small have zero AO reorder changes in the archived prefixes. The unchanged AO can legitimately produce zero changes in those subjobs, so applying `finalize_panel.py` to each cell separately can refuse valid output.

Replace or extend F5, F7, and the §4/§6 launch and finalization text:

> In F5 use the first 100 eligible captured terminal trigger states. Order active Ante 8 Boss states first, then order within each group by SHA256 of `round31-cost:{copy}:{deal}:{step}`. If fewer than 100 are eligible, stop and amend. Use the 99th smallest of the 100 single-thread Mac wall times for the whole LD computation. Time the same states at D = 8 if D = 16 exceeds 10 worker-seconds. Record the distribution and apply the written pass rule.
>
> In F7 require the full archived Mac engine identity on the Mac. On Linux require the pinned official Linux 0.2.3 wheel from `round29_check.PLATFORM_ENGINES`, record its full SHA256, and use F6 for cross-platform gameplay equality. Require `api_available() == False` and the platform pin before that host plays a game. Before every Mac job, including the shadow, timings, smoke and each cell launch, record `pmset -g batt` in the launch log and follow the project's power gate.
>
> Compare each completed game as its record becomes available. On a validity stop, prevent further games from starting. At 8.0 active Mac hours stop dispatch and terminate any in-flight work. Retain complete checked records, disregard uncommitted partial records, and count the pilot as incomplete unless every pinned pair finished and passed within the cap. Test the dispatch, cutoff and record handling on fixtures before starting. Each cell is a staging job. Check each job's AO stream, pins and completeness. Treat the cells as one LD pilot panel for the changed-reorder and finalization checks, with a manifest that binds the union of the pinned lists and the cell outputs. Do not feed a single cell to the panel finalizer as a complete arm.

Keep `f = 1.42` for both gates. The Round 30 measurement used three differently sized jobs. The pilot's serial cells include jobs too small to fill 12 workers, so 1.096 is an uncertain substitute. Record the measured pilot factor as a readout. Treat the 36 repeat pairs as part of the 1,245 pilot pairs and charge the smoke separately. Make the 0.25 h addend cover the 60 screens and their launch overhead. No pilot start or cap threshold changes.

### 6. Preserve the fresh-test and offer-log routes

The released fresh block holds 3,000 deals. The fresh-plan route should explicitly carry the positive lower 95% bound for promotion. The current close route also omits item 7's separate shop-records capture when LD stops at the pilot or the offer log fails identity.

Add to §5:

> Gate (a) requires N and the deal count under each power sensitivity to fit the released 3,000-deal range as well as the stated hour limit. A fresh plan retains the deal-paired blinds primary and requires a positive lower 95% bound and all validity gates for promotion. Report paired wins with an interval and the gains and losses by deal and copy. If LD stops before or at the pilot, either go gate fails, or the fresh offer log fails its on/off spent-deal identity check, route the offer collection to a separate shop-records facts pass. If the offer-log check fails, leave it off in both fresh arms and price and freeze that configuration before any fresh game.

## Should-fix items

- The proposed F6 hashes give 40 Ante 8 Boss games in the shadow list before live exclusions. Replace 26 with the actual pinned count and report how many qualify for F5. Use the same screened-out hash namespace for the F6 and pilot lists so that all 30 shadow screen games can be compared against live pilot traces. The current hash lists overlap on two screen games and 15 smoke games.
- For the Ante 8 Boss save rate, publish numerator and denominator on the 152 archived candidates and the separate rate conditional on an executed LD action. The 152 include shared deals across copies. Label the exact binomial interval descriptive and use a deal-cluster interval for inference.
- Call 1.2% the central save-rate forecast and 3–8% Sol's earlier alternative. The save rate informs the win gate along with saves at earlier blinds. Correct the supplement about archived losses to say that the 1,245 *terminal* candidates lost. Some games also had a candidate earlier in a cleared blind.

## Verified premises

- I independently streamed the checkpoint archive and reconciled every world row's blinds and win to the pinned pairs CSV. The recount found 3,000 pairs and 105 world wins, 1,245 plain trigger games, 1,755 screened games, and 152 Ante 8 Boss triggers on 107 deals. It found 659 trigger fills, 315 trigger games at Small or Big Blinds, and 377 games in the targeted shadow stratum. Of 334 archived roll-joker candidates, 131 executed above the preview. The one also at The Hook is copy 2, deal 980267.
- The LH root filters the action table against the mask and Bell's forced slot, uses `discards_left` to decide whether to search, and prefers the control play on a tie. Its log is written after the choice and before the live step. LHF's plain path inherits the root option generator, ranks those options, and writes the rounded maximum into `last_options`. The continuation implementations differ, so F1 should test the zero encoding and route semantics. [LH root and logging](../../../../scripts/lookahead_hand_rule.py#L356), [LHF plain path](../../../../scripts/lhf_rule.py#L689), [controller](../../../../scripts/rust_scripted_shop.py#L1830).
- `_high_pair` uses `_apply_high` on the dict route. That edit raises the chance multiplier and sets Misprint's minimum to its maximum. `_play` steps a clone. `bounds()` computes the low board first. An import-only probe of the official local 0.2.3 venv returned `api_available() == False`. The archived Mac engine SHA256 is `cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1`. [Score high edit](../../../../scripts/rust_score.py#L459), [high accessor](../../../../scripts/rust_score.py#L685), [bounds](../../../../scripts/rust_score.py#L822).

RECOMMENDATION: Keep LD, the 9-net-win gate, the 7 h start rule and the 8 h cap. Revise the screen and prefix contract, bound coverage, deterministic ranker and launcher before the next plan council.
