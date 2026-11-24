# Round 31 Stage F report (round31_plan.md v3 section 3, amendment A1)

Run head on the Mac: `c236e8c12` (job copy `~/personal_projects/balatro_rl/jobs/round31/run`, clean). Code is the
build accepted by code review r5 (`c268e5012`) plus one test-only change (the Round 30 golden test's trace label,
build report "Mac minimum tests"). LD config: D = 16, `EXCLUDED_JOKERS` empty.

| Item | Result | Evidence |
|---|---|---|
| F7 | PASS | below |
| F1 | PASS | build tests |
| F2 | PASS (code and fixtures); played and fill references checked in F6 and the pilot screen | build tests |
| F3(a-b) | PASS, no exclusions; union 0 of 415; The Hook 12 triggers (planned exclusion) | `stageF_F3ab.md` |
| F4 | PASS | build tests |
| F6 / F3(c) | PASS: 467 of 467 games equal their world records; 334 of 334 roll candidates covered; no stop | below, `f6_check.json` |
| F5 | PASS at D = 16: 99th of 100 = 0.109 s (limit 10 s), 0 mismatches | below, `f5_d16.json` |
| F8 | PASS: smoke 36/36 pass; R = 5.56 h (start rule R ≤ 7.0 h); receipt sha256 c9ed0b4f | below, `f8_receipt.json` |

## F7. Engine provenance and power (24 Nov 2026, 04:02 SGT)

On the Mac, at the job copy, `round31_dispatch.host_failures("mac")` returned `[]`:
- `engine_provenance()`: official True, version 0.2.3, wheel `jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl`, sha256
  `cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1`, equal to `round29_check.PLATFORM_ENGINES["mac"]`
  and to the plan's pin.
- `rust_score.api_available()` False.
- `head()`: `c236e8c127ac42f8322e1b1f738780a682c7494a`, not dirty.
- `pmset -g batt`: "Now drawing from 'AC Power'" (90%, AC attached). Load 1.1 before launch, no project job running.

Every Mac job writes its own pmset line: the dispatcher's power log (`OUT/power_log.json`) and the launch file
(`jobs/round31/out/f6_launch_pmset.txt` for F6).

## F1, F2, F4. Build tests at the run head

The tests are listed in `build_report.md` ("Tests for F1, F2, F3(a-b), F4", table rows F1 to F4.7) with what each
asserts. They passed on Linux at the reviewed build (code review r5: 347 passed, 15 skipped) and the Round 31 suites
passed in the Mac minimum tests at `c268e501` (same scripts as this head; only `tests/test_round30.py` differs). Summary:
- **F1.** `test_f1_lhf_plain_all_zero_is_lh_v2s_all_zero`: the LHF plain path's all-zero state is `max(v) == 0` over
  `LookaheadV2._L.options`. LD acts on both paths.
- **F2.** The routing and row tests (`test_ld_acts_at_a_trigger_and_logs_the_control_row`,
  `test_f2_step_asides_write_no_ld_row_and_advance_k_once`, `test_f2_hidden_path_candidate_gets_an_audit_decline_row`,
  `test_candidate_predicate_needs_an_exact_all_zero_play`, `test_screen_validates_archive_row_fields_first`). The
  archive sweep: all 1,718 control fills fail `round29_check.eligible`, and the archive comparator self-check
  covered 3,000 saved world records with full F3(c) coverage (close-out wording, Sol trail review).
- **F4 items 1-7.** `test_f4_1_*`, `test_f4_2_3_public_inputs_only[*]`, `test_f4_2_short_and_empty_pool_*`,
  `test_f4_5_*`, `test_f4_6_*`, `test_f4_7_*`; item 4 by `isolation_state` around every decision in the suite.

## F3(a-b)

See `stageF_F3ab.md` (Opus 5.5 sub-agent, read-only, 24 Nov). Every named class passes from source, with file and line
citations in jackdaw 0.2.3 and `rust_score.py`. Three facts carry the argument:
- every random draw between play and the total comes from `CHANCE_JOKERS`, `CHANCE_CARDS` or The Hook;
- every chance success can only raise or keep the total;
- Glass shatter and card removal run after the score inputs are fixed (the Glass draw comes before the total is
  assigned, when neither chips nor mult can still change).

The build's 33 F3(a-b) fixtures pass at this head. A new probe covers the fixtures' gaps (The Tooth, The Ox and
Matador on rolling boards, Matador through The Club's debuff, Blueprint and Brainstorm copies of Space, Bloodstone
and Lucky Cat). It played 600 real engine plays with 0 cases of total > U (`/tmp/round31_f3ab/probe_live.log`).
`EXCLUDED_JOKERS` stays empty, so no amendment is needed. The Hook has 12 terminal triggers (Ante 4 Boss 1, Ante 6
Boss 7, Ante 7 Boss 4; copy 2 deal 980267 also holds a roll joker).

## F6. Shadow run

Launched on the Mac at 04:03 SGT, 24 Nov (20:03 UTC, 23 Nov):
`round31_dispatch.py run shadow --out ~/personal_projects/balatro_rl/jobs/round31/out/shadow --platform mac --workers 12`,
under `caffeinate -i` (`jobs/round31/f6.sh`). It finished at 05:33 SGT: closed `complete`, 467 records, all `pass` in
the ledger, no power pauses, 5,402 active seconds (1.5 h) at W = 12. Manifest head `c236e8c12`, platform mac.

The standalone check, `round31_check.py shadow ../out/shadow --json ../out/f6_check.json` on the Mac, returned
`{"games": 467, "recorded": 467, "status": "PASS"}` with no stops and `coverage_failures` empty. Copy:
`facts/f6_check.json`.
- **Identity.** Every game equals its world record under the Round 31 archive comparator in end-to-end mode. No LD
  action ran (`ld_actions` 0, `games_with_ld` 0), no truncation, no failed or missing game.
- **F3(c).** `roll_coverage`: 334 of 334 archived roll-joker candidates covered, none uncovered, including the one at
  The Hook (copy 2, deal 980267). The per-game checker held U at or above the executed control total at every
  supported plain candidate, and U equal to it on static boards; no comparison failed.
- **Descriptive outputs.** The trigger set holds 437 games; the shadow wrote 449 LD log rows in all, the extra ones
  audit rows. Counts below are over LD rows:
  - routes of U: high board 357, static preview 69;
  - ranker levels: C1 419, C2 1, first-largest fallback 3, none 0;
  - declines: The Hook 12, hidden 10 (the hidden-only screen games), hidden and Mr. Bones 1, Mr. Bones 1, U at or
    above need 2. No candidate was declined for an empty offered discard;
  - two control clears at a candidate, both declined for Mr. Bones (copy 1 deal 980980 step 137, copy 2 deal 980159
    step 148), and both replays cleared as archived;
  - Mac seconds per trigger for LD's whole computation inside the game, over the 423 timed trigger rows: 0.095 (copy 1 0.095, copy 2 0.091, copy 3
    0.100). No Linux shadow was run, so there is no Linux figure;
  - shadow cost ratio against the archive 1.082, elapsed factor 1.024, 135.5 s per game.

## F5. Cost

On the Mac after F6, at the final exclusions (none): `round31_dispatch.py f5 shadow/captures --out
jobs/round31/out/f5_d16.json --platform mac --draws 16` (`jobs/round31/f5.sh`, pmset AC at launch and in the result's
`launch_power`). Ran 05:34-05:35 SGT. Copy: `facts/f5_d16.json`.
- 100 captured terminal trigger states in the frozen order (40 active Ante 8 Boss states first, then by the
  `round31-cost` hash), each timed single-thread in a supervised worker.
- The 99th smallest of the 100 wall times: 0.109 s (median 0.058 s, maximum 0.110 s). Limit 10 s. PASS.
- Each retimed result equals the shadow's logged LD result (`mismatches` 0, no row failures). No pause or wait.
- D stays 16, so there is no amendment and F8 runs at the shadow's config.

## F8. Timed smoke and reprice

Smoke on the Mac (pmset AC at launch, `jobs/round31/out/f8_launch_pmset.txt`), 05:35-05:42 SGT:
`round31_dispatch.py run smoke --out jobs/round31/out/smoke --platform mac --workers 12` (`jobs/round31/f8.sh`), the
36 pinned smoke games in the LD arm (LHF2RR78LDAOa4), one block in hash order with no cell barriers (A1 item 2).
Closed `complete`, 36 of 36 records `pass` in the ledger (per-game checker: stops and F3(c) coverage), no pauses,
408 active seconds. Head `c236e8c12`, W = 12. The smoke's outcomes count toward nothing; Stage P replays the 36 games
and each must repeat exactly.

`round31_dispatch.py f8 --smoke-out ../out/smoke --shadow-out ../out/shadow --out ../out/f8_receipt.json`:
`{"status": "PASS", "R": 5.557, "r": 1.0371, "failures": []}`. Copy: `facts/f8_receipt.json`, sha256
`c9ed0b4f9794cb5ff3bd025cc0620f54a59139cce9b77e6004110a66bf254ed8`.
- r = 4,155.9 active worker-seconds in the LD arm over 4,007.1 archived seconds for the same 36 games = 1.0371.
- R = 1.42 x 1.0371 x 155,686 / 43,200 + 0.25 = 5.557 active Mac hours (recomputed by hand: 5.5574). S re-summed from
  the archive: 155,685.79.
- **R ≤ 7.0 h, so Stage P may start** after the Stage F review.
- The receipt binds the head `c236e8c12`, LD config (D = 16, no exclusions, module sha256 `1c1faeda...`), platform
  mac, W = 12, the 8.0 h cap, and the smoke and shadow manifests and ledgers by sha256.

## Stage F status

Every item passes. Stage F closes after the fresh Sol review (protocol step 6). Stage P then runs at exactly this head
and config with this receipt.

## Corrections and storage (after the Sol Stage F review, 24 Nov)

`advisor/round31_stageF_sol.md` (STAGE F: CLOSE) asked for four small fixes, made above and here:
- F5 median is 0.058 s (the report first gave the 50th value, 0.054 s). The 99th value 0.109 s is unchanged.
- F6 denominators stated: 437 trigger-set games, 449 LD rows, 423 timed trigger rows.
- After the golden-test fix, three Mac minimum-test failures remain, all pre-existing (build report "Mac minimum
  tests"). The F3(a-b) fixtures use 200 seeded RNG streams per case.
- **Measured storage.** Smoke records 7.0 MB for 36 games (about 0.20 MB per game, 0.40 MB of it traces in all); the
  shadow out is 87 MB (83 MB of records, 3.3 MB of captures). The pilot's 1,305 games at that rate need about 260 MB,
  not the plan's 45 + 30 MB estimate. The Mac has 605 GB free, so this changes nothing.
