# Trail review: gapw01 (29 Oct 2026)

Reviewer: a sub-agent that did no part of the work. Read: `gapw01_campaign.tsv` (25 rows, 14:04:55Z to 19:41:00Z),
the frozen pre-registration, `gapw01_facts.md`, the three advisor notes, entry 35, the README row, the results page,
`per_seed.csv` and `eval_summary.csv`, `data/gapw01/*.json`, `gap_noise.csv`, the five failure-analysis CSVs,
`runs/gapw01_*/bc_log.json`, the panel `results.json` files, the `logs/gapw01_*` and `shop_panel_gapw01_*` logs,
`tests/test_gap_weight.py`, git history 7d60f19..b242e40 and the T3 checkpoint refs, and transcript `6b0cd768…jsonl`
(parsed for tool calls, test results and owner messages). I re-ran `tests/test_gap_weight.py` on 2 threads (9 passed).
Nothing else run; nothing edited but this file.

## What checks out

- **Freeze.** sha256 of `gapw01_preregistration.md` is `c22b775f…1d63c2`, as in the freeze row (15:27:22Z); the only
  commit touching it is 7874cc7; `git log -p 7874cc7..HEAD` on the file is empty; working tree clean. The pre-review
  draft survives in checkpoint ref 0226870 (held-out gate 0.26 vs 0.330, lambda 2/5/15), so the reviewer's seven
  required changes are checkable against it: all seven are in the frozen text.
- **Rules applied as written.** Pilot choice: lowest batch-2 share lost with discard share at or below 0.40 picks
  L=45 (0.236 < 0.244 < 0.263 < 0.285; discard shares 0.275 to 0.320). Boundary rule: L=45 chosen, so L=135 was
  cloned (pilot log 16:16:14Z to 16:55:42Z) and reported as the last point. Mechanism gate 0.236 <= 0.26. Panel gate
  +0.44 >= +0.2. Primary verdict: seed 3 at -0.32 and copies-mean CI -0.13..+0.45, so "no measured difference" is
  correct. No seed dropped; the three seeds, both panels and all four pilot folders are present. `final.zip` in
  `gapw01_s1` and `gapw01_l45_s1` hash identically (`ba3516f6…`). The lambda row (16:56:41Z) precedes the seeds 2-3
  launch (17:25:45Z), as the pre-registration requires. No amendments to the frozen rules were made.
- **Predictions before results (commit times).** Pilot advisor's +0.25 (-0.2..+0.7) committed in 66e6704 at 17:03:31Z;
  the seed-1 +C panel finished 17:24:37Z. Seeds 2-3 prediction (+0.15 / +0.25, 70% null) committed in 6c3e359 at
  18:48:44Z; the seed-2 +C panel finished 19:11:25Z, seed 3 19:38:02Z. Readout predictions were in the frozen file.
- **Numbers.** Every paired figure in the verdict row, entry 35 and the README recomputes from `per_seed.csv`:
  +0.44 ± 0.50 (100/86), +0.37 ± 0.52, -0.32 ± 0.49; copies-mean +0.16 ± 0.29 (10.74 vs 10.57); vs run07 -0.24 ±
  0.48 (95/111), -0.99 ± 0.54, -0.89 ± 0.48, copies-mean -0.70 ± 0.34 (11.44); vs lookahead + C -2.35 ± 0.44 (13.09);
  vs teacher01bca_s1 +1.23 ± 0.54. Zero-blind 7 / 9 / 7 (slot01 7 / 7 / 6); games below 6 blinds 48 / 55 / 63
  (63 / 69 / 58); 2 / 2 / 3 wins; own shop 2.90 / 2.86 / 2.77; mean ante 4.18 / 4.11 / 4.03. Arm A equals the plain
  row on all 300 seeds for every copy. Results page: 13 clone intervals vs run07 + C, -2.19 to -0.24, 12 wholly below
  zero, 0 above.
- **Batch-2 and held-out readouts** match the JSONs on every clone (share lost, head on/off, discard share, exact,
  non-tie, 0.4+ bin). `bc_log.json`: kept epochs 16 / 16 / 13 / 50 / 20 / 31, seconds 2,849 / 2,822 / 2,588 / 2,338 /
  3,015 / 3,312; kept-minus-minimum held-out share lost 0.058 / 0.105 / 0.080 (entry: 0.06 to 0.11). Gap-noise table
  recomputes from `gap_noise.csv` (569/569 reproduced; 0.69/0.64, 0.89/0.85, 0.98/1.00, 1.00/1.00; corr 0.90/0.89;
  sd 0.053).
- **Failure analysis** recomputes from the CSVs: 104/298 (35%) holding discards, lookahead clears 70 of them (67%),
  0.94 unused per death, in reach 66%, weak board 31%, best combo 55% of 1,139 hands, 48 games below 6 blinds;
  slot01_s1 156/297 (53%), 1.54; run07_s1 79/297 (27%), pool 19%. "Clearing combo offered but not played, 33 (11%)
  on both" holds with the script's definition (deaths with at least one such hand); holding a discard among them 22
  -> 12.
- **Tests before code.** Transcript: `test_gap_weight.py` 5 failed (14:12:17Z) -> 5 passed (14:12:56Z); the by-gap
  test 1 failed -> 6 passed (14:23Z); registration test 1 failed -> 7 passed (14:24Z); the two review tests 2 failed
  -> 21 passed (15:22Z to 15:24Z); full suite 144 passed at 14:27Z. All in the freeze commit, as the trail says.
- **Corrections logged, not edited.** The 19% -> 27% run07 comparator is a superseding row (18:48:44Z) and entry 35
  carries 27%. The owner got the published URLs and an "Attention" section in the final report (19:41Z).

## What the owner should know

**Readout 4 was never run.** The frozen file pre-registers hand-play diagnostics on panel seeds 100000-100049, own
shop, with a prediction (five-card discards fall from 66% toward the lookahead's 40%). No row, no data
(`data/jackdaw_ca0c061/hand_play_slot01` exists; nothing for gapw01), no mention in entry 35 or the final report. It
was the one readout aimed at *what* the copy throws, which is the mechanism the term is supposed to change.

**Two readout-1 predictions are missing from the trail and the entry.** Kind error in the held-out gap >= 0.4 bin,
predicted 0.25 or less: gapw01 0.275 / 0.381 / 0.372 (slot01 0.47 / 0.36 / 0.37), missed on all three seeds and
essentially unchanged on seeds 2 and 3 (batch 2: 0.273 / 0.344 / 0.341 vs 0.404 / 0.374 / 0.409). This is the bin
the hypothesis section said holds "about half of what is lost". Zero-menu play agreement "unchanged at 1-3%":
held-out 0.8 / 0.3 / 2.8%. The 18:45:04Z row reports the other six readout-1 items and omits these two.

**The owner was not in the loop.** The transcript has one owner message, the launch line. Freeze, lambda, both gates,
the seeds 2-3 launch and the write-up all ran under the standing instruction, and the freeze row itself says the
question whether that instruction covers freezes is open (slot01 review, flag 4). One advisor agent
(`a0129cbeb46113452`) did the draft review, the revision check, the pilot round and the seed-1 round; it proposed the
lambda 5/15/45 shift and the batch-2 gate, then judged them. The close-out went to a different fresh agent, which
is right.

## Attention

1. **Medium. Readout 4 skipped without a row** (pre-registration "Secondary readouts" item 4). Evidence: no
   `hand_play*gapw01*` under `data/jackdaw_ca0c061/`, no trail row, entry 35 silent. Fix: run it (own shop, 50
   seeds, as slot01's readout 4) or log a row saying it was dropped and why, and say so in entry 35.
2. **Medium. Unreported missed predictions** (row 18:45:04Z, entry 35 "Less than predicted"). Evidence:
   `data/gapw01/agreement_gapw01_{l45_s1,s2,s3}.json` 0.4+ bin kind error 0.275 / 0.381 / 0.372 vs predicted <= 0.25;
   zero-menu play 0.8 / 0.3 / 2.8%. Fix: a superseding row listing both; one sentence in entry 35: the term barely
   moved the largest-gap bin on seeds 2 and 3.
3. **Low. Entry 35 wording overreaches on seeds 2 and 3.** "Errors moved from the teacher's discards to its plays in
   every gap band" holds for seed 1; on seed 3 the 0.4+ teacher-play error fell (0.24 -> 0.22) and the 0.2-0.4 band
   moved 0.29 -> 0.30 (`batch2_gapw01_s3.json` vs `batch2_slot01_s3.json`). "The advisor found the lowest such epochs
   are partly noise and partly copies that discard far too often" rests on seed-1 epoch-1 reproductions
   (`gapw01_pilot.md` section 2); the seed 2 and 3 minima (epoch 12, 0.183 / 0.229) were not examined. Fix: "on seed
   1" in both places.
4. **Low. "Discards where the teacher does" (title, "Supported").** Batch-2 discard share 0.313 / 0.296 / 0.302 vs
   the teacher's 0.247 and slot01's 0.251 to 0.260; teacher-play kind error rose in 10 of 12 bins. The copies discard
   more, mostly where the teacher does. Fix: say that; the entry's own "Errors moved …" sentence already implies it.
5. **Medium (process). Standing instruction still unscoped; one advisor across four rounds.** Evidence: transcript
   owner messages (1); freeze row 15:27:22Z; final report 19:41Z "Your answer is still pending". Fix: the owner states
   whether freezes and gate decisions may proceed without them, and whether the reviewing advisor may also run the
   result rounds of the experiment it shaped.
6. **Low. Evidence pointers that will not resolve.** `notes/decisions/gapw01_preregistration_DRAFT.md` (rows
   15:25:31Z) exists only in T3 checkpoint refs 0226870 (original) and c9020fe (revised), never in a commit;
   `/tmp/gapw_facts.py`, `/tmp/gapw_mass.py`, `/tmp/gapw_b2.py`, `/tmp/adv_next/kind_by_gap.py`,
   `/tmp/gapnoise_smoke.csv` (rows 14:24:36Z, 15:25:31Z) exist today and will not after a reboot. Fix: commit the
   original draft beside the frozen file (or cite the ref in a row); move the /tmp scripts under `scripts/` or
   `notes/decisions/`.
7. **Low. Batched timestamps.** Five rows share 14:24:36Z and three share 16:56:41Z; the transcript puts the tooling at
   14:12Z to 14:24Z. The `ts` column is when the row was written, not when the decision was made. Prediction order is
   still provable from commit times, so no harm here; log as you go next time.
8. **Low. Seed-3 watches not in the write-up.** Held-out exact 0.460 (watch 0.45), kept epoch 31, batch-2 exact 0.496;
   the seed-1 advisor asked for them beside seed 3's panel row (`gapw01_seed1.md` flag 4). Entry 35 explains seed 3's
   -0.32 by nothing. Fix: one clause in the "What was observed" paragraph.
9. **Low. README row says "on held-back games"** for 0.31 -> 0.24 / 0.27 / 0.26. Those are batch-2 figures; "held-back"
   reads as the 44 held-out games (0.33 -> 0.25 / 0.29 / 0.31). Fix: "on the second recorded batch".
10. **Info. Not closed.** Entry 35 is interim, "what next" is pending the close-out advisor, `handoff.md` is still
    slot01's (3d08b03), and protocol step 7's "done when" is unmet. Expected at this point, not a defect; the
    close-out should also resolve flags 1 and 2 before the handoff.
