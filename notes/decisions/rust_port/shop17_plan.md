# shop17 plan: LH v2 hand-play headroom on the shop13c finals (obs v2), test time, no training

Round 18 (`notes/decisions/owner_questions.md`, decided by recommendation, commit 42f13d37). Facts:
`rust_port/shop17/facts/diagnosis.md` and `diagnosis.txt` (non-panel deals 900000-900399). Never a reward term.

## 1. Facts (checked 14 Nov 2026)

- Six test-time shop arms on shop13c_s1-s3 (OH, PAO, XAO, FAO, FSAO, OSAO) gave NO MEASURED READING on the panel; on 400
  non-panel deals OSAO - AO is -0.177 +/- 0.125 (unplanned, exploratory). A free-slot xMult buy adds no next-blind score
  (median log ratio 0.000); the agent sells 30% of rule buys within one blind (4% of its own buys).
- Where AO games end (1,200 non-panel games): 76% at Ante 5 or later or won; 807 of 1,177 losses at a Boss; lost blind at
  a median 0.76 of target; 51% of losses with a discard unused. A score shortfall at Antes 4-6, i.e. board power and hand
  play.
- The only HELPS in the line: shop11 LH2AO - AO +0.420 +/- 0.122 on shop10v (panel, entry 51). LH v2 = scripted honest
  lookahead that plays hands and discards from Ante 5 on (`scripts/rust_scripted_shop.py` arm `LH2AO`: lh=2, ao=True).
  shop13c + AO (14.62 / 14.82 / 14.66) is at shop10v's LH2AO level (14.77 / 14.57 / 14.79): the headroom is open.
- Cost: shop11 ran 1,800 LH games in 3.3 h at W=12 (45-54 s per LH game; about 2-4 s without LH).

## 2. The arm (Round 18 Q1)

LH2AO on shop13c_s1-s3+ov2, LH exactly as shop11 ran it (same code path, same config; its identity block pinned equal to
shop11's recorded LH2AO identity apart from the model and agent fields). No new rule code. AO from shop13's record.

## 3. Cells

Panel 100000-100299, greedy: new LH2AO x 3 copies (900 games) and the AO rerun x 3 (900 games, must equal shop13's
recorded AO, results sha b3a281f4...). Confirmation (only if triggered, section 4): deals 910000-910299, LH2AO and AO x 3.

## 4. Readouts and rule (Round 18 Q3, Q4)

- **Primary P = LH2AO minus AO** (shop13 recorded AO after the rerun matches), deal-paired copies-mean over 300 deals,
  95% (z 1.96, k = 1). HELPS (gate met, lower end above 0, loophole review clean) / HURTS (upper end below 0) / NO MEASURED
  READING. Exploratory: LH's gain was first read on these deals (other copies).
- **Exposure gate:** every copy at least 30 of 300 LH2AO games in which LH changed a choice (shop11 counters).
- **Forecast before data:** from the calibration (section 6), AM1 with the paired sd and the 95% half-width. Prior
  stated now: the effect is expected smaller than shop11's +0.42 (the base already sits at that level); NO MEASURED
  READING is a plausible outcome.
- **Confirmation trigger (fixed now):** if P reads HELPS, run deals 910000-910299 (LH2AO and AO, 3 copies) with the same
  rule; confirmed if its lower end is above 0. Not run otherwise.
- **What it decides (fixed now):** a next pass that teaches hand play (a stronger teacher, evaluated on about 1,000
  unseen deals) only if P's lower end is at least 0.17 and the confirmation's lower end is above 0; otherwise hand-play
  teaching is set aside and Round 19 turns to the late-game money.
- **Descriptive:** per copy; Antes 1-4 (must be 0 difference), blinds from Ante 5; wins; final-blind distribution and
  losses at The Needle / The Wall; discards unused at the lost blind; LH changed / stepped-aside counts; dollars at
  Ante 6+ shops; **the Obelisk tracking line** (standing owner item; shop16_check's code).

## 5. Validity (minimum list plus this pass)

1. Start models: shop13c_s1-s3 final.zip sha256 equal to their pins; module and wheel identity as shop13-16.
2. AO rerun equal to shop13's recorded AO row for row (game, blind and hand rows).
3. LH2AO equal to AO through Ante 4 on every deal (blinds, hands, events), and on games ending before Ante 5 equal throughout.
4. LH config / identity block equal to shop11's (except model and agent).
5. 300 deals per cell once each; no masked actions taken, no dead ends, no truncation.
6. Loophole review: LH acts only in hand phases from Ante 5; no stalls (steps per game in range); LH never reads hidden state
   (shop11's honest-view counters: face-down / hidden-order step-asides counted, not exceptions).

## 6. Build, smoke, calibration, panel

- Build (Opus sub-agent): `scripts/shop17_check.py` (verify-pins, validity incl. items 2-4, record, readout with the
  Obelisk line reused from `shop16_check.py`, calibration-report), `tests/test_shop17.py` for the new checks only,
  `shop17/build/smoke.sh`, `calibration.sh`, `shop17/results_panel.sh`. Reuse shop11/shop16 checkers' functions; no change
  to rule, wrapper, native or observation code (so no clean-clone regression).
- Minimum tests (`notes/minimum_tests.md`) on the Mac at the final code; one smoke (LH2AO and AO on deals 900500-900503,
  1 copy) showing start, gates and provenance.
- Calibration: deals 900400-900499, 3 copies, LH2AO and AO (600 games, about 300 LH games); changed games, paired sd, the
  95% forecast; written as AM1 before the panel. Sets the forecast only.
- Panel: 1,800 games; then validity, record, readout. Workers from `scripts/machine.py`.

## 7. Stop rules

An identity or validity failure is an INVALID RUN until explained (no verdict). A crash resumes from the checkpoint. A
gate miss gives INADEQUATE EXPOSURE. A result that looks like a loophole goes to the owner before it is recorded.

## 8. Sol plan r1 (AGREE, no must-fix) should-fixes (14 Nov 2026, before any smoke, calibration or panel data)

Review: `rust_port/advisor/shop17_plan_sol_r1.md`. Folded into the build:
1. The confirmation (910000-910299) is a separate validated dataset: the fresh AO rerun is its comparator, its own
   interval (never pooled with the panel), its own output and record folders; panel evidence is never overwritten; only
   the new LH2AO panel cells are recorded (AO is not re-exported).
2. Equality checks cover hands and events through Ante 4 and throughout games ending before Ante 5, against shop13's
   recorded AO rows; early-ending LH rows equal AO on every AO field with added LH counters zero; LH2AO identity minus
   `lh` equals shop13's recorded AO identity and its `lh` block equals shop11's recorded LH2AO (`shop11/results/E11.json`).
3. The readout states: blinds beaten; a nominal exploratory interval on a reused panel, conditional on the three copies;
   k = 1 is not campaign-wide coverage. The interval uses the observed panel sd; the calibration gives only the AM1
   forecast 1.96 x sd(copies-mean paired differences) / sqrt(300). Arm, gate, threshold and trigger stay frozen.
4. Two decisions from unrounded endpoints: confirmation trigger = valid, gated, clean HELPS; teacher eligibility = that,
   panel lower end >= 0.17, and a valid, gated, clean confirmation with lower end > 0. Boundary cases in `tests/test_shop17.py`.

## 9. Amendment AM1: forecast from the non-panel calibration (2026-11-14T14:43:22Z; calibration data only, before the panel)

Calibration deals 900400-900499, 3 copies, LH2AO and AO (600 games, 13:57:51Z-14:42:43Z, 45 min at W=9; build e8a1196;
`shop17/build/calibration.txt`, checks PASS). LH changed a choice in 74 / 77 / 78 of 100 games per copy (panel gate 30 of
300). Paired sd of the copies-mean difference 1.135: **95% forecast half-width for the panel 0.129**. Calibration D
+0.447 is not a result and changes nothing in the rule. Frozen: arm, primary, gate, confirmation trigger, the 0.17
teacher threshold. Panel cost forecast from the calibration's 62-74 s per LH game: about 2-2.5 h at W=9.

## 10. Result and Sol result r1 (AGREE, no must-fix) (15 Nov 2026)

- Panel (exploratory, reused): P = LH2AO - AO (shop13 recorded) **+0.380 +/- 0.119** (CI +0.261 to +0.499), per copy
  +0.273 / +0.317 / +0.550; gate 239 / 237 / 225; validity PASS; loophole review clean: **HELPS**. Forecast 0.129, observed 0.119.
- Confirmation (fresh deals 910000-910299, AO rerun as comparator): C **+0.382 +/- 0.122** (CI +0.260 to +0.504),
  per copy +0.417 / +0.383 / +0.347; gate 239 / 237 / 213; validity PASS; loophole clean: **HELPS, confirms**.
- Decision (frozen section 4): **teacher pass ELIGIBLE** (panel lower 0.2608 >= 0.17; confirmation lower 0.2600 > 0).
  Wins descriptive: panel 13 vs 8, confirmation 23 vs 16 of 900.
- Costs: calibration 45 min, panel 2 h 06 min, confirmation 2 h 22 min (W=9; LH games 62-74 s).
- Sol eval r1 (`advisor/shop17_eval_sol_r1.md`): AGREE; numbers recomputed from per_seed.csv; record adds rows only;
  should-fixes 1-2 done (`shop17/results/loophole_review.md`). Next-pass view: eligibility authorises planning the teacher
  pass, not an expected +0.38 for a student (shop12: agreement 0.60-0.65, +0.097 +/- 0.310); matched plain
  continuations, multiple copies, separate label / held-out / ~1,000 unseen evaluation deals (910000-910299 now seen),
  imitation checked on consequential late-game and student-visited states; predeclare the meaningful effect.
