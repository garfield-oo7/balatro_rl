# Round 28 plan council, Opus seat, round 3 (final)

21 Nov 2026. Read-only review of `round28_plan.md` DRAFT r3 (sha256 0e7138790ff9e8c7..., at 37b8eef49). Opus 5.5,
high. I did not write the plan. No games, no code edits, no commits; single-process diagnostics at nice 19. I consulted
the built-in advisor (Fable) once, before writing. It asked me to read the permission guards and the Round 27 tests'
use of 963xxx, to correct my truncation count (see check 5), to give exact text for the items below, to compute the N
at which Q4b's nominal power falls under 0.5, and to supply the fallback text.

**Verdict: AGREE. Q4b: ACCEPT.** No blocking item. Every r2 change I checked matches the code and Sol's r2 text, and
the Q4b text quotes my r2 model correctly. The should-fixes below are wording. None of them changes a rule, a gate or a
route. The plan thread can apply them at the freeze as editorial fixes, logged in the freeze row.

**What AGREE covers.** r3 as written, with or without should-fixes 1-6. If Sol objects to Q4b, AGREE also covers the
r2-rule fallback, provided the fallback text in should-fix 2 is applied so that the frozen plan states one rule.

## Q4b: ACCEPT

- **The quoted figures match my r2 note** (`round28_plan_opus_r2.md` should-fix 1). P(go) under the r2 rule is
  0.24-0.49 / 0.04-0.24 / 0.00-0.03 / 0 at +0.20 / +0.30 / +0.40 / +0.60 points, effect only. It is 0.05 / 0.001 at
  +0.20 points with 2% / 4.56% baseline flips. P(net flips >= 10) is 0.65 / 0.96 / 1.00 / 1.00, and 0.000-0.006 with no
  effect. Power at 2,000 deals is 0.99 / 0.59. I did not rerun the model.
- **The fresh test's false-adoption rate is unchanged.** N_run comes only from pilot data on spent blocks, and it is
  fixed in the sizing record before any Stage 2 game. HELPS needs the interval, the sign-flip p and 5 trades per copy
  on fresh deals. A smaller N lowers power. It does not raise the Type I error. Cost stays under the 2,000-deal cap
  (17-21 Mac h), and Round 29 (LHF) can reuse the Stage 2 controls.
- **N and N_run are used consistently.** N_run appears in go condition 3, condition 5, "Expected", the Stage 2 block,
  the gates, the permissions and section 8. N appears only in the sizing formula. Section 10 states the 2,000 cap.
  At N_run = 2,000, condition 3 needs pilot trades per copy >= 1,850 x 5 / 2,000 = 4.6, so at least 5. That is
  consistent with HELPS's 5 per copy.
- **What I accept.** N has no upper limit under Q4b. Take nominal power at +0.20 points on 2,000 deals as
  Phi(sqrt(7.85 x 2,000 / N) - 1.96), with the 1.10 margin inside N. It falls below 0.5 when N > 7.85 x 2,000 / 1.96^2
  = 4,087, about 4,100 after rounding, which is s1 > 0.0415.
  - At the plan's expected N of 2,850, power is 0.65. At 3,500 it is 0.56.
  - I do not ask for a power floor. It would add an untested parameter in the last round. A low-power Stage 2 can end
    NOT SHOWN but cannot adopt falsely. The sizing record prints the power, so the result council sees it before the
    Mac hours are spent.

## BLOCKING

None.

## SHOULD-FIX (editorial; exact text)

1. **Q4b record (section 7).**
   - *Power sentence.* Replace "With N_run = min(N, 2,000): at 2,000 fresh deals the nominal normal-interval power is
     about 0.99 at +0.30 points and 0.59 at +0.20 points with 7.8% total flips." with: "With N_run = min(N, 2,000): at
     2,000 fresh deals, Opus r2's model (s from its median N; sign-flip and trade conditions not modelled) gives a
     nominal normal-interval power of about 0.99 at +0.30 points (effect only) and 0.59 at +0.20 points with 7.8% total
     flips."
   - *Power formula.* In condition 5, after "prints the nominal power at +0.20 points for 2,000 deals", add: ", Phi(sqrt(7.85
     x 2,000 / N*) - 1.96) with N* the unrounded N (margin included); it is below 0.5 when N > about 4,100".
   - *Reference.* Replace "(S5)" with "(`round27_plan.md:192`; S5, the N > 2,000 stop, is at :157 and :189)".
2. **Fallback text (applies only if Sol objects to Q4b).** Without it, three sentences of the frozen plan state Q4b as
   the rule.
   - Section 0 Q4: replace "**Q4b (new in r3):** Stage 2 then runs at N_run = min(N, 2,000) deals." with "and the
     sized N <= 2,000 deals (N_run = N)."
   - Condition 5: replace "**Q4b: N_run = min(N, 2,000).** If N > 2,000, Stage 2 still runs at 2,000 deals, and the
     sizing record prints the nominal power at +0.20 points for 2,000 deals. (r2 rule, kept as the fallback if a seat
     objects to Q4b: stop when N > 2,000.)" with "N must be at most 2,000 deals; N_run = N."
   - "Expected": replace "so Stage 2, if it runs, runs at N_run = 2,000." with "so the expected outcome is a stop at the
     pilot (P(go) under this rule: 'Why Q4b')."
   - Retitle "Why Q4b" to "Q4b, considered and not adopted (r3)".
3. **The sizing record and the Stage 2 smoke depend on each other.** Both Stage 2 ranges need the sizing record
   (section 9). The record must exist before any Stage 2 game, yet it prints hours "repriced from the Stage 2 smoke".
   No gate or route reads the hours, so this does not block.
   - Condition 5: replace "the projected Mac hours (repriced from the Stage 2 smoke and the frozen skip rule)" with
     "the projected Mac hours (Round 27's 0.83-1.07 h per 100 deals and the frozen skip rule; the Stage 2 smoke's
     repricing is logged in its own row after the smoke and before the first experiment chunk)".
   - Section 7 Machines: replace "repriced from the smoke" with "repriced from the smoke in that row".
   - Section 10: replace "repriced from the Stage 2 smoke" with "repriced from the Stage 2 smoke in that row".
4. **The pre-sale cash check (section 3) states two rules.** The header says a failed live check invalidates the game.
   The parenthetical says such a game "cannot trade".
   - `ineligible()` (`replacement_rule.py:374-387`) passes a pair with negative starting cash when `spendable_dollars +
     sell >= cost` and `a >= 0`. So the case is reachable.
   - It cannot occur in the pool: the minimum cash at stop is $6 (Stage A) and $7 (Stage B), and `floor0` keeps B1's
     rerolls at $0 or above. In Stage 2 it fails closed to route 1.
   - Keep Sol's assert. Replace "(so a Credit Card game with negative cash before the sale cannot trade even if the
     estimated final cash is >= 0)" with "(so a Credit Card trade from negative cash fails this check and the game is
     invalid evidence, even if the estimated final cash is >= 0; no pool stop had cash below $6)".
   - I do not propose a new B1 gate or stop name. Sol has not seen one.
5. **Empty-list chunks (section 7 Gates).** Replace "each chunk counts only when both jobs are complete" with "each
   chunk counts only when its control job and, unless its committed B1 list is empty, its B1 job are complete".
6. **B1 tests on 963xxx (section 9 Tests).**
   - Section 9 requires the strict head manifest for B1 on 963000-963059, checked through an admission that the panel
     passes to worker entry.
   - Round 27's game tests call `rss.play_seed(..., rss.ShopController(arm), 963000, ...)` directly
     (`tests/test_round27.py:88`), with no panel and no manifest.
   - Add: "B1-playing tests run through `rust_shop_panel.py` at the build head with the strict manifest, or set the
     worker admission as `tests/test_round27.py:160-172` sets the production environment."
   - This is executable either way, so it is a nit.

## r2 changes, checked against the code

| Change | Check | Result |
|---|---|---|
| Sol r2 B1, live cash checks | `execute()` (`replacement_rule.py:567-612`) calls `on_step(snap, entry)` before each play, so B1 can check cash, the sale credit and the buy price before each step without editing R. R already asserts final dollars = `a`, the board and `HalfSwap`. | Holds; the one wording point is should-fix 4 |
| Sol r2 B2, comparison rule | `shop25_check.py:128` `TIMING_KEYS = (*c22.TIMING_KEYS, "rr_seconds")`, and `shop22_check.py:104` gives `seconds, rao_seconds, rb_seconds, valuation_seconds, decision_seconds`. `round27_check.py:313` is `gameplay(ident)` = `drop(ident, *EXPORT_KEYS)`, the identity projection. The retention-prefix fields named (`end_blinds_done`, `removed_*`, `bought_back`, `picked_back`) are the `TRACK_COLUMNS` (`replacement_rule.py:156-159`), written by `_remove`, `before_step` and `finish` (:692-724). | Correct |
| Sol r2 B2, test / smoke order | Section 4 text plus the section 9 parenthetical on the `rr_log` test | Consistent; nit in should-fix 6 |
| Sol r2 B3, boss gate, termination, Stage 2 lists | Gate 6 is scoped to exit-23 pairs. Truncations and dead ends become invalid evidence, as in shop25's validity gate (`shop25_check.py:34`, `:547`). See check 5. Full control validation comes before list derivation, and empty lists are handled. | Correct; nit in should-fix 5 |
| Sol r2 B4, permissions | Guards at `rust_scripted_shop.py:249-312` (shop25, Round 27), worker entry `:813-818`, and the panel precheck at `rust_shop_panel.py:740-765`. Today, `check_shop25_deal` admits 964000-965249 to Round 27 arms only under `ROUND27_PRODUCTION=A`, and `check_round27_deal` refuses 966000-966599 without `ROUND27_PRODUCTION=B`. So a Round 28 bypass in both guards is necessary, and the plan states it. The CLI flag sets an environment value, as `--round27-production` does. 963000-963059 and 976200-979999 have no guard today. | Executable |
| Opus r2 SF2-SF8 | Smoke order, the paired supplement, the named timing keys, the Stage 2 scorer ceiling, the smoke outside N_run, the sign-flip formula and generator, LHF's amendment, the handoff reservation | All present |
| Q4b | See above | Quoted correctly; should-fixes 1-2 |

**Nothing new breaks in r3.** The live checks, the comparison rule, gate 6 and the permission paragraph do not
conflict with section 3's consequences, with the accounting gate, or with the go rule. The only inconsistencies I
found are should-fixes 3, 5 and 6.

## Checks run (one process, nice 19)

1. Verified the plan's sha256 (0e7138790ff9...) at 37b8eef49. Read the r2 -> r3 diff, Sol r2 and my r2 note.
2. Read `shop25_check.py:120-140` and `:28-40` / `:545-580`, `shop22_check.py:104`, `round27_check.py:295-360`, and
   `replacement_rule.py:370-395`, `:560-615`, `:156-160` and `:692-740`.
3. Read `rust_scripted_shop.py:249-312` and `:805-830`, `rust_shop_panel.py:740-770`, and how
   `tests/test_round27.py` plays 963000 (direct `play_seed`, an environment-set permission table, the `--round27-head`
   route).
4. Measured cash at stop on the 353 pool rows (`floor_stops*.tsv`): minimum $7 (Stage B) and $6 (Stage A); none below
   $5 and none negative.
5. Counted `dead_end` over the 4,860 archived Round 27 game rows (B01-B12 both arms, smoke, Stage A rerun and
   treatment): 0. The rows carry no `truncated` key, so that count measured nothing for truncation. The precedent for
   treating a truncated game as invalid is shop25's validity gate, which refuses truncated games.
6. Q4b arithmetic: power Phi(sqrt(7.85 x 2,000 / N) - 1.96) is 0.65 at N = 2,850, 0.56 at 3,500, and 0.5 at N =
   4,087. The quoted model figures were compared against my r2 note, not recomputed.
7. Checked the references: `round27_plan.md:192` ("never picks a smaller N"), `:157` and `:189` (S5), and the lever
   council's budget term (`next_after_round27_sol_r2.md:19`).

VERDICT: AGREE
Q4B: ACCEPT
