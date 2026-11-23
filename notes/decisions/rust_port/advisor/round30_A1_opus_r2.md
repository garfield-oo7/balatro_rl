# Round 30 amendment A1, council r2: Opus seat

Reviewer: Claude Opus 5.5 (fresh seat `opus`), 23 Nov 2026. Brief `round30/amendment_A1_brief_r2.md` (sha256
749e5a78e6e94aefba14df057163d5be862fdaa894ea137d4218ac8b235f954f, checked). Reviewed `round30/amendment_A1.md` v3
(sha256 f95480a41d945b42753d5444fb0e7cf69e0bdc75069320ef9629e9be83905ec6, checked) against the frozen plan
`round30_plan.md` v4 (sha256 8484b832378d..., checked), the round-1 reviews (`advisor/round30_A1_sol_r1.md`,
`advisor/round30_A1_opus_r1.md`), the prototype `round30/build_stop/proto_reroll.py` (read, not run), the worktree
code at head 20e4bc8ba, and the engine source in `jackdaw-wt/score-api-023`. No game was played. The only file written
is this one.

**Verdict: AGREE**

All four round-1 blocking items are resolved in the v3 text. D7, D7b and D4 are consistent with each other and with
the code. I found no new defect that would make a smoke, Stage A or Stage B result wrong. The should-fix items below
are wording fixes and test-hygiene points.

## Round-1 blocking items against v3

| Item | v3 text | Status |
|---|---|---|
| Sol B1, pre-check (predicate vs engine mask) | A1.1 "Pre-check" bullet, lines 31-35: Sol's text verbatim, plus the note that the engine checks phase, money and voucher state only | **Resolved.** Only the direction predicate-true and flag-false is a failure. That direction is the only one that can disagree: `can_reroll_boss` (`select.rs:132-138`) is `dollars - bankrupt_at - 10 >= 0` and (Retcon, or Director's Cut and not `boss_rerolled`). 3.2's predicate adds the ante, the slot and the list, and `bankrupt_at` is 0, so predicate true implies flag true. |
| Sol B1, D2 | lines 45-51, Sol's text verbatim | **Resolved.** The bare-engine half now requires refusal only where the engine refuses (outside blind select, `action.rs:474`; no voucher; below $10; a second reroll with Director's Cut alone). The Small, Big, earlier-Boss and unlisted-Boss states are tested as pre-check declines with the engine flag true. |
| Sol B2, D4 | lines 53-61: Sol's text verbatim, then Opus's concrete columns | **Resolved.** At blind select the displayed boss is checked from the game state, and the obs v2 timing is kept. The active-blind check moves to the first hand-play decision. |
| Sol B2, A1.2 / D7 | lines 68-73, Sol's text verbatim | **Resolved.** Same engine action and state in both runs. Only the `action_type` argument to `ObsCompat.apply` differs, so the cash and boss changes no longer confound the comparison. |
| Sol B2, live smoke timing (7.1, A1.6) | A1.6 lines 108-109 | **Resolved** (wording point in should-fix 2). |
| Opus B1 | same as Sol B1 | **Resolved.** Sol's wording ("decline without stepping") covers Opus's point that a true flag with a false predicate is the normal case. A decline sends no action and moves no counter (D2 checks this). |
| Opus B2, D4 and D7 | D4 concrete text (lines 58-61) and D7b (lines 74-82) | **Resolved.** D7b carries Opus's D7 text, including the sentence that the network's next observation is the one the reroll step returned. A1.4 (line 96) makes the play loop replace `obs`. |

## D7, D7b and D4: consistent

- **D7** compares a production reroll (`action_type=21`) with the same reroll where only `ObsCompat.apply` receives
  `None`. At blind select both values take the same branches. `_reroll_rule` takes the
  `phase != HAND, != game_over` branch either way (`obs_compat.py:249-250`). In `apply`, the only test on
  `action_type` outside hand play is `!= REDEEM_VOUCHER` (`:214`), and 21 and `None` both pass it. So D7's strict
  field-by-field equality holds with no exceptions, as it requires.
- **D7b** compares the states before and after the reroll. The `ObsCompat` state does not move. `_last_hand` is `None`
  at blind select. The H rule adds `hands - prev[1]` and `discards - prev[2]`, both 0. `_prev` is rewritten as the same
  `("blind_select", h, d)` tuple, `_post_round` stays False and `_rr` stays `None`. The "unchanged by assertion"
  columns also hold against the engine:
  - `[6:10]`: `blind_on_deck` is not touched by `reroll_boss` or `reroll_boss_body` (`select.rs:112-129`).
  - `[18]`, `[122:130]`: rebuilt from the last hand-play record (`obs_compat.py:261-262`).
  - `[130:133]`: `reroll_boss_body` sets the on-deck Boss to "Select", which `blind_select_build` already set
    (`select.rs:54`).
  - Non-global keys: the shop areas are emptied at `leave_shop` (`shop.rs:365-383`), and `shop_actions` is zeros
    outside `("shop", "pack_opening")` (`rust_shop_view.py:408-416`). So the `can_afford` column (`observation.rs:1126`)
    cannot move. No v2 extension file reads dollars at blind select (`honest_view.py:115, 143` is the hand-play
    preview).
  - The debit list (`[12]`, `[229]`, `[233]`, cash-scaling joker values) matches `observation.rs:683, 806-809, 846`.
- **Against D4:** D7b's `[18]` and `[122:130]` unchanged at blind select is D4's "preserve the existing obs v2 timing
  there" and its "`[122:130]` still holds the last hand-play row". D4's "displayed Boss is the replacement" is a game-state
  read (`round_resets.blind_choices.Boss`), and D7b does not assert it in the observation. The tests do not overlap or
  conflict:
  - D7 tests the last-action input.
  - D7b tests that the reroll moves nothing in the observation but the debit, and that the stepped observation is the
    one handed on.
  - D4 tests the timing and the selected boss.

## New blocking items

None.

## Should-fix

1. **The `finally` removal of the temporary entry (A1.4, line 97).** After a successful step, `CompatGymEnv.step` has
   already replaced `_action_table` with a fresh enumeration (`compat_env.py:247-250`), and the prototype removes
   nothing (`proto_reroll.py`, the `try`/`finally` resets only `scripted`). A literal `pop()` in the `finally` would drop
   a real entry from the fresh table. D6's live assert would catch that only if it runs after the `finally`.
   Replacement for "`rw.scripted = False` and the removal of the temporary entry sit in a `finally`":
   "`rw.scripted = False` sits in a `finally`. In the same `finally`, remove the temporary entry only if that same
   object is still the table's last entry (the exception path). After a successful step the table is already the fresh
   enumeration and is left alone. D6's live assert runs after the `finally`."
2. **A1.6 wording.** "blind select shows the replacement" should read "at blind select,
   `round_resets.blind_choices.Boss` is the replacement (a game-state read; the observation's blind block keeps its
   existing timing, as D7b asserts)". This stops the smoke check from reopening round-1 B2.
3. **D7 and D7b reference states must be deep copies.** The H rule mutates `_rec` in place
   (`self._rec.hands_left += ...`, `obs_compat.py:221-222`), and the observation arrays are written in place. Add to
   D7b: "the before state is a deep copy of `ObsCompat`'s fields and of the observation, taken before the step". Add
   the same to D7's "prior compatibility state identical". Without this, a held reference makes D7b pass whatever
   happens.
4. **A1.5: name the reference commit.** "no diff to `native/`, ..." should read "no diff from `f6b0baa46` (the v4
   freeze) to ...", as D1 does.
5. **Plan section 11's Tests bullet** still lists "D1-D5 (section 4)". Add to A1.5: "Section 11 Tests: D1-D5 becomes
   D1-D7b (section 4 and A1.2)." A1.1 and A1.2 already make D6, D7 and D7b block the smoke, so this keeps the plan
   consistent with them.
6. **Deal scope of the fixtures.** The parenthetical "fixtures use only spent deals 980000-980999 and probe deal
   988006, never 983000-985999 or 953000-955999" sits inside D1. D2's panel-stack fixtures and D5's step-599 fixture
   name no deal. The build brief already forbids those ranges (`build_brief.md:26-27, 62`), and A1.8 keeps that, so
   this is not blocking. Move the parenthetical to a sentence after D6 that covers D1-D7b and every Round 30 unit
   test.
7. **Live D7b on the smoke rerolls (optional).** The `ObsCompat` state equality and the "unchanged by assertion"
   columns are cheap to check on every real smoke reroll. This would extend the 988006 fixture (Bell, reached by the
   bypass) to listed-boss states. Add it to A1.6's live checks if the builder agrees.
8. **Header.** Line 1 still says "DRAFT v3". Change it to the frozen label when the log row records the hash.

## What I verified

- The three checksums above. Worktree head 20e4bc8ba. `git diff f6b0baa46 HEAD -- native/ scripts/` is empty.
- The Director's Cut column is 94: `G_VOUCHERS = 90` (`observation.rs:68`), and `v_directors_cut` is index 4 of the
  sorted `VOUCHER_KEYS` (`:86-91`).
- Plan 3.2 against `can_reroll_boss`, with `bankrupt_at` 0 (plan 3.1).
- A Director's Cut redemption by anything other than the rule fails the evidence gate before S* (plan section 6). So
  A1.4's "pre-check runs only in games where the DC rule bought Director's Cut" equals 3.2's "owns Director's Cut" in
  every valid game.
- LHF's `before_live` does nothing outside an F blind (`lhf_rule.py:433-434, 744`). A DC step at blind select does not
  touch it.
- `BlindRecorder` opens a row only on entering hand play (`blind_recorder.py:157-158`). A reroll at blind select adds
  one step to its counter and writes no row, so D4's Ante 8 Boss row carries the replacement as specified.

## What I could not check

- No observation was produced after a real reroll. The D7 and D7b pass predictions come from reading `obs_compat.py`
  and the engine source.
- I read the engine in the `jackdaw-wt/score-api-023` checkout, not the installed wheel's compiled code (the
  prototype's output on 988006 agrees with it).
- I checked the `hand_summary` and `menu` keys at blind select only by a grep for dollar reads in the v2 extension
  files. `consumable_usable` has no dollar term.
- I did not exercise the D2, D3 and D5 fixtures.

## Note on the file under review

This review covers the briefed v3 (sha256 f95480a4..., the committed text at 20e4bc8ba). While I was writing it, the
working copy gained an uncommitted A1.9 (sha256 f8f78792... at the time I looked). It credits Sol r2's should-fix
items, and it covers my should-fix 1 (the entry is removed only if still present) and 3 (independent snapshots for D7
and D7b). A1.9 is labelled "no change to any gate", and I read nothing in it that changes the verdict. I did not review
it as a whole.
