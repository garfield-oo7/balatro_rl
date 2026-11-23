AGREE

# Round 31 plan council, Opus seat, round 1 (23 Nov 2026)

Seat: Opus 5.5 (claude-opus-5-5, high). Reviewed `notes/decisions/rust_port/round31_plan.md` (DRAFT v1) at round31
head 1397af281, against `round31/lever_decision.md`, `round31/lever_brief_r3.md`, both facts notes, `exposure.out` /
`candidate_rows.json` and the lever council notes. Read-only. Diagnostics: one `rust_score` import in the Linux
production venv and one pass over `candidate_rows.json` (`nice -n 10`, 2 cores). No game or engine step ran. I
consulted the advisor tool (Fable) once before writing and checked each of its points against the code.

I would freeze the plan as written. I found no objection that makes the pilot or a later fresh test invalid. Every
literal misfire I found fails closed: it stops the pilot, so the outcome is "adopt nothing", never a wrong result.
Should-fix items 1-4 below close those misfires at little cost. Apply them before the freeze if this round allows
edits; otherwise apply them in the build as amendment rows.

## Blocking

None.

## Should-fix (not blocking), with replacement text

1. **What "equal end to end" strips for the LD arm (stops 2 and 7, F6).** F6 excepts `ld_log`, but stops 2 and 7 say
   "equal the control exactly" and do not except it. Round 30's precedent is
   `round30_check.end_to_end_failures` (`scripts/round30_check.py:690-711`). It strips its own `dc`/`dc_steps` row
   fields and then calls Round 29's comparison. That comparison strips `lhf_*` and compares only the declared streams
   (`round29_check.py:483-494`). Any `ld_*` counter that `LDHand.row_fields` adds to the game row would fail every
   screen-check and declined game. Add to section 7, under `round31_check.py`:
   > Every end-to-end and prefix comparison in Stage F and Stage P (F6, stops 2, 7 and 8) removes the `ld` identity
   > block, the arm label, any `ld_*` row field and the `ld_log` stream from both sides before Round 30's
   > `end_to_end_failures`, and compares nothing else differently. A fixture test shows that a declined-only LD game
   > and its control pass, and that an LD game with one action fails.

2. **F7 stops a Linux shadow run.** F6 lets the shadow run on Linux. F7 stops on "a mismatch with the archive's
   `identity.engine`", which is the macOS arm64 wheel `cded1ff5...`. Round 30 pinned each machine's own wheel
   (`round30_plan.md:251`, `:351`). Replace F7's last sentence with:
   > Each machine runs its own pinned official jackdaw 0.2.3 wheel: the Mac the archive's `cded1ff5...`, Linux the
   > wheel Round 30 pinned for Linux. Both report `api_available() == False`. A wheel other than the machine's pin
   > stops. A Linux shadow game is compared with the Mac archive under Round 30's machine-identity rules.

3. **Stop 6 has no reference after the first LD action.** The archive has no executed total for a candidate state
   after a save. Replace stop 6 with:
   > 6. U below the archived executed total at an archived candidate row (the first candidate state of each game,
   > before any LD action).

4. **Order inside Stage F, and the smoke's head.** F5 takes its fixture states from F6, and the repeat check needs
   the smoke and the pilot at one head. Add at the top of section 3:
   > Order: build tests (F1, F2, F4, F7), then F6 with F3(c), then F3(a)/(b), F5 and F8. An F3 exclusion or an F5
   > change of D is an amendment row written before F8. Stage P runs at the exact head and configuration of the
   > smoke. Any code or configuration change after the smoke repeats F8.

5. **The smoke's W.** r compares smoke worker-seconds with archive seconds taken at W = 12. A smoke at a lower W runs
   faster per game, so r and R come out too low. In F8 add: "The smoke runs on the Mac at W = 12, `--chunks 12`, as
   the pilot does."

6. **The power rule at the pilot launch.** Section 4 says Linux is the fallback only for checks. AGENTS.md says that
   if the Mac is on battery and the owner says no, or does not answer within 5 minutes, the work runs on Linux. Add
   to section 4 "Machine":
   > If `pmset` shows battery at launch, follow AGENTS.md (ask the owner, 5-minute timer). If the work moves to
   > Linux, the whole pilot runs there at W from `scripts/machine.py`. R and the cap are converted by the
   > Linux-to-Mac worker-second ratio measured in the shadow run, and the move is logged. Never split the pilot
   > across machines.

7. **F2's sentence needs a qualifier.** LH v2 step-asides return `None` and write no `lh_log` row
   (`rust_scripted_shop.py:1836-1846`; only LHF F step-asides write `lhf_aside` rows). Write "every routed decision
   that returns an action (no step-aside) writes one `lh_log` row ...". The F2 test should count non-step-aside calls
   against rows.

8. **The missing lever item 4 readout.** Item 4 says "log any control clear after a candidate trigger". Add to the
   section 4 readouts: "control clears after a candidate row (the 5 Mr. Bones rows: (2,980159), (2,980187),
   (1,980783), (2,980783), (1,980980)), with LD's declined row at each".

9. **Screen-check coverage of the 138 hidden-only games.** Lever item 3 names the superset of all candidate rows
   (1,383 games). The plan replays the 1,245 plain games and screens out the 138 hidden-only ones. That is a faithful
   carry only because LD never acts on the hidden path (trigger: `last_f` absent or `path == "plain"`). I checked that
   the screen has no gap here: LH v2 sets `n_face_down = 0` on every call (`lookahead_hand_rule.py:366`), and no
   candidate row without `lhf` has `n_face_down > 0` (0 of 1,388). A 60-game hash sample of the 1,755 screened-out
   games holds only about 5 hidden-only games. Replace the screen-check sample with "20 of the 138 hidden-only games
   (`sha256("round31-screen-h:{copy}:{deal}")`) and 40 of the 1,617 games with no candidate row
   (`sha256("round31-screen:{copy}:{deal}")`)". The count and cost stay the same.

10. **Ranking cost.** Action step 2 scores "every 1-5 card play of the new hand": 218 previews per draw on an 8-card
    hand, up to 272 draws, so about 59,000 previews per trigger. LH's own search uses `pv.structural_combos_v2` inside
    `value` (`lookahead_hand_rule.py:290`, `:302`). If F5 fails on this cost, the pilot dies on a design choice rather
    than on LD. Replace "over every 1-5 card play of the new hand" with "over `pv.structural_combos_v2(new hand)`, the
    play set LH v2's search uses".

11. **Cerulean Bell (18 Ante 8 Boss triggers).** Every offered discard must contain the forced card. A keep set that
    keeps the forced card gives a discard without it, so the filter drops it. `hand \ c` never contains the forced card
    either, because `c` must. At Bell, LD will therefore mostly fall to the unranked "first largest" fallback. In
    action step 1, add: "Under a forced card f, a keep set K that holds f becomes K \ {f} (f is discarded too) when
    the discard then has at most 5 cards." The fallback level by boss is already a readout. This item matters for the
    Ante 8 Boss save rate, which is the number the pilot exists to measure.

12. *(Optional, efficiency.)* Fourteen sequential cell jobs at W = 12 include cells of 1, 2, 4, 7 and 8 games, and
    each job idles workers at its tail. Grouping the jobs as Ante 8, Ante 7, Ante 6, and Ante 5 with Ante 4 keeps the
    Ante 8 readout first and cuts the tails. f = 1.42 in R already covers the tails, so this is optional.

## The plan's questions (section 9)

- **Q1, f: keep 1.42 in both F8's R and gate (a).** The pilot's 14 sequential cell jobs carry tail costs that Round
  30's single-job 1.096 did not. The 0.32 gap in f is about 1.2-1.3 h on a 5.4-6.2 h pilot, so it covers those tails
  and the unpriced continuations of saved games. In gate (a), f does not bind. When gate (b) passes (at least 9 wins,
  so roughly 25-35 saves), deal-level N is a few hundred deals even under the Δ x 0.75 and s x 1.25 sensitivities. My
  sketch: about 30 saves of about 1.5 blinds give Δ ≈ 0.015 and s ≈ 0.09, so N ≈ 260 at base and ≈ 470 at Δ x 0.75.
  H(470) ≈ 8 h at f = 1.42. The conservative value therefore costs nothing where it matters.
- **Q2, shadow list: enough as written.** The 377 games cover every Hook and chance-joker trigger, including all 334
  roll triggers (Opus r3 check 2), and Stage P's stop 6 checks U on all 1,245 anyway. The shadow's other jobs need
  far fewer games: control identity under the new head and instrumentation, the `offered_disc` and Mr. Bones
  descriptives, and F5's states. Do not shrink it. At about 2 Mac hours it buys early detection, and it is not
  charged to the pilot cap.
- **Q3, fallback: keep C1 → C2 → first-largest, with the Bell adjustment in should-fix 11.** Because U < need means
  the control's play cannot clear, any legal discard is weakly better than the play, so the fallback is a save-rate
  question, not a safety question. The readout of fallback level by cell and boss is enough to judge it.

## Premises I verified

1. **The trigger state's code** (`scripts/lookahead_hand_rule.py:356-396`). `choose` resets `last_reason`,
   `last_options` and `last_best` on every call (`:363`), advances `k` once (`:364-365`), sets `n_face_down = 0`
   (`:366`), and builds `offered_disc` from the mask with Bell's forced card (`:377-379`). On the shortcut (`s >= need`
   or `discards_left == 0`, `:387-388`), `last_options` stays `[]`. On a tie the play wins (`:392`). The search's play
   option at `hands_left == 1` is `1.0 if s >= need else 0.0` (`:314-315`). So "`last_options` non-empty with max 0"
   is exactly the archived `best_value == 0` at `hands_left == 1` (`note`, `:465-467`). The LHF plain path has the same
   root, shortcut, options and tie rule (`lhf_rule.py:689-716`). It sets `last_options = [(("f", ()), best_value)]`
   only when the search ran (`:798`), so the same trigger test applies (F1 still confirms the values).
2. **The bound's code** (`scripts/rust_score.py`). `_apply_high` sets `probabilities_normal = HIGH_N` (1e9) and
   Misprint `min = max` (`:459-463`). `is_static_deterministic` checks `CHANCE_JOKERS` and Lucky or Glass cards in the
   hand (`:466-470`). `bounds()` builds the low board first (`:834-835`), which is why the plan avoids it. `_board` /
   `_high_pair` are private but readable (`:648-662`). `_edited_dict` disables The Hook and replaces `rng` only when a
   seed was taken (`:560-569`). That is why F4.5's independent-context requirement is needed.
3. **The production wheel has no score API.** In `~/.cache/jdvenvs/py-rust023` (Linux), jackdaw 0.2.3 reports
   `rust_score.api_available() == False`, with `CHANCE_JOKERS` = {8_ball, bloodstone, business, misprint,
   reserved_parking, space} and `HIGH_N` = 1e9. I did not probe the Mac wheel. F7 does that.
4. **Routed decisions and `lh_log`** (`scripts/rust_scripted_shop.py:1830-1846`). Every non-step-aside routed decision
   calls `note` before the env step. `note` takes `a_lh`, so at an LD action the LH row's `lh_type` and `lh_targets`
   show the discard, while the pre-action fields stay those of LH. The existing live assertions already cover LD:
   `isolation_state` is asserted around `choose` (`:1833-1835`), and `assert m[a_lh]` (`:1844`) checks the mask. So
   F4.1 and F4.4 also hold in every live game, not only in tests. Step-asides write no row (should-fix 7).
5. **The counts** (from `round31/facts/candidate_rows.json`, 1,388 rows). Plain terminal rows: 1,245 (by copy 399 /
   427 / 419; 729 deals). Ante 8 Boss: 152. Hook, chance joker or roll joker: **377**. That count uses entry boards
   only, because the JSON has no end-board keys; the list script must also add end-board keys, as F6 says. 26 of the
   377 are at the Ante 8 Boss, which matches F5's "all 26". Sources: 659 control fills, 534 played-eligible, 52
   played-skip. 7 are LHF plain rows. None has Mr. Bones. The 5 non-terminal rows all have Mr. Bones on the entry
   board, and 1 of them is hidden. `exposure.out` also gives 12 Hook triggers (none at the Ante 8 Boss) and 900 / 900
   equal totals on boards with no roll and no Hook.
6. **The seed spans are disjoint.** LD uses 909540 = LH_SEED + 31. The only other offset in `scripts/` is LHF's
   `LH_SEED + STREAM` (29, `lhf_rule.py:806`).
7. **The full combo table.** `make_env` defaults to `full_combos=True` (218 combos, `balatro_wrappers.py:134-135`), so
   every 1-5 discard of an 8-card hand is in the table. Larger hands are subsampled by the env generator, which LD
   reads through the mask and never steps.

## Constraint carry (brief Q2)

The plan carries the following:
- Sol r3's bound wording, in section 2 (bound U, rules 1-5) and stop 5.
- Opus r3's eight checks:
  1. money and Hook: section 2 rules 3-4 and F3(a);
  2. 334 acceptance: F6(i), F3(c) and stop 6;
  3. 7 h start: F8;
  4. 10 s work limit: F5;
  5. LHF plain: F1;
  6. suppressed replay equals the control: stop 7;
  7. first trigger at the terminal row: stop 4;
  8. pmset: section 4.
- The first-trigger fields the archive verifies: stop 3.
- AO in both arms: section 7, `ao=True`, with `ROUND31_ARMS` in `PINNED_ROUTES`.
- A new module with the pinned files unedited: section 2, plus the D1 pin.

Only lever item 4's "log any control clear" is missing (should-fix 8).

RECOMMENDATION: Freeze round31_plan.md as written (AGREE), and before the freeze apply should-fix 1-4 (the end-to-end strip list for `ld_*`/`ld_log`, per-machine wheel pins in F7, stop 6 scoped to archived candidate rows, and the Stage F order with the smoke-head rule), with 5-11 as amendments in the build. Keep f = 1.42 in both places, keep the shadow list, and keep the fallback with the Bell keep-set adjustment.
