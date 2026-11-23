AGREE

# Round 31 plan council, Opus seat, round 2 (23 Nov 2026)

Seat: Opus 5.5 (claude-opus-5-5, high). Reviewed `notes/decisions/rust_port/round31_plan.md` (DRAFT v2) at round31
head 763a37c0e against my round 1 review (`advisor/round31_plan_opus_r1.md`) and the r2 brief. Read-only. No
diagnostics ran: every check below is a code read or a `git diff`. No game or engine step ran. I consulted the advisor
tool (Fable) once after drafting and checked each of its points against the code and the diff before applying it.
The branch head has since moved to d1f5289b1 (a v3 draft after Sol r2). This review covers v2 at 763a37c0e, as
the brief asks, and does not review v3.

I would freeze v2 exactly as written. All 12 of my round 1 should-fix items are in v2. I accept both places where v2
departs from a seat's exact wording. No v2 change adds a blocking problem. The should-fix items below are wording and
fallback details. Each one either fails closed (a stop or an amendment row) or changes only how well LD can save a
hand, never whether the result is valid.

## Q1. My round 1 items, as applied in v2

None of my round 1 items was blocking. Each should-fix item is in v2:

| r1 item | Where in v2 | Resolved |
|---|---|---|
| 1 `ld_*` strip list | Section 4, comparator paragraph 1, with the fixture test | yes |
| 2 per-machine wheel pins | F7 (Mac `cded1ff5...`; Linux from `round29_check.PLATFORM_ENGINES`, which exists at `round29_check.py:152`) | yes |
| 3 stop 6 scope | Stop 6 ("at an archived candidate row ... before any LD action") | yes |
| 4 Stage F order, smoke head | Section 3 "Order" | yes |
| 5 smoke at W = 12 | F8 | yes |
| 6 power rule at the pilot launch | Section 4 "Machine" | yes, see should-fix 2 |
| 7 step-asides write no row | F2 ("whether it writes a row or returns without one") | yes |
| 8 control-clear readout | Section 4 "Readouts" | yes |
| 9 screen quota | F6 (iii) and Section 4 "Deals and arm" | yes |
| 10 ranker play set | Section 2 action step 2 | yes |
| 11 Bell keep sets | Section 2 action step 1 | yes, see should-fix 3 |
| 12 four grouped jobs | Section 4 "Order" | yes, see should-fix 1 |

## Q2. v2's departures and new text

I read the full v1 to v2 diff (`git diff 1397af281 763a37c0e -- notes/decisions/rust_port/round31_plan.md`, 191
insertions and 85 deletions). Every removed or rewritten passage maps to an item in section 10. I found no unlisted
change. I read the rewrites that Sol's items brought in: F2, the archive comparator, F3, F5, the launcher and cap,
and gate (a). None of them weakens a check from v1. My r1 constraint carry still holds under the renumbered stops:
"suppressed replay equals the control" (old stop 7) is now in stop 2's zero-LD clause; the first-trigger fields are
stop 3; first trigger at the terminal row is stop 4; the 334 roll-board acceptance is F3(c) with stop 6.

1. **Ranker play set: accept.** The ranker only chooses which legal discard LD takes. It has no part in the trigger
   test, the bound U or any validity stop, so a smaller play set cannot make a result invalid. It can only make LD
   choose a weaker discard, which the pilot measures. `structural_combos_v2` is the play set that LH v2's own
   `value`, `greedy_playout` and therefore `last_options` use (`lookahead_hand_rule.py:290`, `:302`). LD therefore
   ranks hands the same way as the search whose all-zero result triggers it. The cost figure is right: the full table
   has 218 combos (`make_env` `full_combos=True`), and 218 x 272 = 59,296 previews per trigger at D = 16. Sol's
   every-combination text would put F5's 10-second limit at risk for a design choice, not because of LD itself.
2. **Screen lists: accept.** F6 (iii) takes the first 10 and the first 20 of the two hash orders. The pilot takes the
   first 20 and the first 40 of the same orders. So the 30 shadow screen games are a subset of the 60 pilot screen
   games, as Sol asked, and the quota covers the 138 hidden-only games, as I asked. The shadow arm and the LD arm
   both compare each game end to end with the archive, so a game that appears in both stages is checked twice, not
   counted twice.
3. **The `note` override (Sol item 1 text, new in v2): feasible as written.** The live call is
   `ctrl.lh_player.note(seed, steps, k_lh, d_lh, table, int(a), a_lh, ...)` (`rust_scripted_shop.py:1845`). Base
   `note` builds `lh_type`, `lh_targets` and `changed` from `a_lh` (`lookahead_hand_rule.py:195-205`). An
   `LDHand.note` that passes the saved `out` to `super().note` leaves those fields and `counts["changed"]` exactly
   as the control writes them. The executed action stays `a_lh`, and `assert m[a_lh]` (`:1844`) still checks the LD
   action against the mask. This is consistent with stop 3, which compares `lh_type`, `lh_targets` and `changed` at
   the cut.
4. The four grouped jobs, the power rule and the `ld_*` strip list add no blocking problem. v2 binds the four jobs
   into one pilot panel for the reorder and finalization checks and forbids feeding a single job to the finalizer.
   That rule holds as written. (I did not read `ao_check` for this point.)

## Blocking

None.

## Should-fix (not blocking), with replacement text

1. **Section 4 "Order" still opens with "One job per cell".** That contradicts "The cells run as four sequential
   jobs" two sentences later, and the plan does not say how games are ordered inside a grouped job. With W = 12
   workers in parallel, the order matters only for what the 8-hour cap cuts. Replace "One job per cell, in the order
   of" with "Cells, in the order of", and replace "Hash order within a cell." with:
   > Inside each of the four jobs, games are dispatched cell by cell in the order above, in hash order within a cell.

2. **A move to Linux is a configuration change, and the ratio may not exist.** Section 4 "Machine" converts R and
   the cap "by the Linux-to-Mac worker-second ratio measured in the shadow run". F6 runs the shadow on the Mac when
   it is idle and on AC, so the likely case is a shadow on one machine, which gives no ratio. A control-replay timing
   on Linux would also fall outside the Round 31 admission, which covers only the LD and shadow arms (section 7). In
   addition, F8's smoke runs on the Mac at W = 12, Stage P must run "at the exact head and configuration of the
   smoke", and stop 7 requires an exact smoke repeat. A pilot on Linux at another W is therefore a configuration
   change that repeats F8 under section 3's own rule. Replace the sentence "R and the cap are converted ... and the
   move is logged." with:
   > The move is a configuration change: F8 is repeated on Linux in the LD arm at that W, r and R come from that
   > smoke (start only if R is at most 7.0 Linux-converted hours), the cap is converted by the Linux smoke's
   > worker-seconds over the Mac smoke's for the same 36 games, and the move is logged as an amendment row.

   As written, the plan fails closed here: a move with no ratio needs an amendment row before any Linux pilot game.

3. **Under Cerulean Bell, C2 is always empty.** `offered_play` and `offered_disc` both keep only targets that hold the
   forced card (`ok`, `lookahead_hand_rule.py:376-379`; verified). So `c` holds f, and `hand \ c` never does. Bell
   decisions therefore go from C1 straight to first-largest. Add to action step 1, after the C2 sentence:
   > Under a forced card f, C2 is `{(hand \ c) ∪ {f}}` when that discard has at most 5 cards and is in `offered_disc`.

   This affects only the save rate at the 18 Ante 8 Boss Bell triggers, not validity. It can go in as an amendment
   row before F8.

4. **Stop 6's parenthesis says "through the cut".** A game where every candidate declined has no cut. Replace "(each
   game's candidate states through the cut, before any LD action)" with "(every archived candidate state of the game
   before its first LD action, or all of them when LD never acts)". The meaning is clear from F3(c), so this is
   wording only.

5. *(Note, no change.)* The ranker scores the new hand over `structural_combos_v2` without Bell's forced-card
   constraint on the next play. Bell picks its forced card again after the draw, so the ranker cannot model it
   without hidden information. Leaving it unconstrained keeps the ranker public-only. The fallback-level-by-boss
   readout will show any effect.

## Premises verified in code

1. **`structural_combos_v2`** (`scripts/public_view.py:189-205`, v1 `hand_combos.py:24-63`). It returns sorted,
   deduplicated hand-index tuples of 1-5 cards (groups of 2-4, two pair, full house, straights, 5-card flushes, the
   top card and the top five, `:59-63`). It is v1's `structural_combos` when the hand holds no Stone, with Stone
   fills otherwise. It takes the
   hand list alone, so it applies to a reconstructed post-draw hand. For an empty hand, the plan's "best score zero"
   rule applies.
2. **LH v2 uses it in its search** (`lookahead_hand_rule.py:290`, `:302`). The root `best` (the play `c` and
   `best_score`) is taken over `list(offered_play)`, every mask-legal play (`:383`), not the structural set. So U's
   static route (rule 1) is the best over all legal plays, as section 2 says.
3. **`keep_sets_v2` gives at most 17 keep sets** (`public_view.py:220-262`; v1 `hand_combos.py:79-120`): the best
   play (1), all paired cards (1), straight windows (at most 10), suits with 4 or more cards (at most 4) and the top
   cards (1), deduplicated (`:112-120`, `return sorted(set(out))`). Each set is padded so that the discard has at most
   5 cards (`:115-117`, v2 `public_view.py:259-261` the same). So
   "at most 17" and the Bell rule "when the discard then has at most 5 cards" are both well defined. A 5-card discard
   plus f gives 6 cards, so that keep set drops out, as intended.
4. **The Bell filter** (`lookahead_hand_rule.py:376-379`): `forced = rw.forced_card_index()`, and both offered maps
   require `forced in card_target`. This is the source of should-fix 3.
5. **The `note` path** (`rust_scripted_shop.py:1830-1846`, `lookahead_hand_rule.py:195-205`, `:465-468`). See Q2
   point 3. `best_value` and `best_score` come from `last_options` and `last_best`, which LD never writes.
6. **Round 30's strip precedent** (`round30_check.py:690-711`) strips `dc` and `dc_steps` before
   `r29.end_to_end_failures`, as the comparator paragraph cites.

RECOMMENDATION: Freeze round31_plan.md v2 as written (AGREE). Apply should-fix 1 (the grouped-job order wording), 2 (a Linux move repeats F8 there) and 4 (stop 6 wording) in the freeze if the editor touches the file anyway, else as amendment rows before F8. Should-fix 3 (Bell C2) is an optional save-rate amendment before F8.
