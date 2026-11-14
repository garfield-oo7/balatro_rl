AGREE

Fresh independent GPT-6.1-Sol result review at 4c0d2b54 (15 Nov 2026, SGT).
Read-only except this file; used git, awk and other read-only shell tools; no Python, tests or builds.
Paths below are repository-relative. R = notes/decisions/rust_port/shop17/results;
P = notes/decisions/rust_port/shop17_plan.md; D = data/jackdaw_0.2.3;
C = data/shop17_confirm910000. CSV checks used all three copies, not a selected copy.

## Must-fix

None. The primary numbers and the frozen routing verdict are correct. Teacher pass ELIGIBLE is justified.

## Evidence and interpretation

- Independently recomputed from D/per_seed.csv and C/per_seed.csv: for each deal take the mean of the three
  LH2AO-minus-AO differences; report its mean +/- 1.96 * sample_sd / sqrt(300). All 12 cells have 300 distinct
  greedy rows and full expected coverage, with no duplicate keys or missing pairs. This matches the implementation
  (scripts/shop17_check.py:548-554,589-594; scripts/shop15_check.py:296-310) and frozen P:31-42,83-87.
- Panel: D = 0.380000000000000; sd = 1.053055577733490; half-width = 0.119164456570109;
  lower/upper = 0.260835543429891 / 0.499164456570109 (R/out/readout.txt:5-9).
- Confirmation per-copy means, LH2AO / AO: 15.060000 / 14.643333; 14.893333 / 14.510000;
  14.480000 / 14.133333. Blinds sums are 4518/4393, 4468/4353, 4344/4240 over 300 games each,
  independently matched in C/shop_baseline/shop13c_sK+ov2+shop{LH2AO,AO}/runs.csv:1-301.
  C = 0.382222222222222; sd = 1.079787381982497; half-width = 0.122189444988411;
  lower/upper = 0.260032777233812 / 0.504411667210633 (R/out_confirm/readout.txt:5-9).
- Counted lh_changed > 0 in the LH runs.csv files: panel 239/237/225, confirmation 239/237/213.
  All exceed 30. Both validity reports PASS (R/out/validity.txt:1-7; R/out_confirm/validity.txt:1-7).
  Panel lower >= 0.17 and confirmation lower > 0, with clean reviews, satisfy the exact frozen decision;
  scripts/shop17_check.py:650-664 and R/out_confirm/decide_final.txt:1-5 agree. No pooled interval was used.
- Equal exposure totals in copies 1-2 are not duplicated trajectories: aligning deal positions by subtracting each
  block's offset gives 98/92/116 different changed-game indicators across copies 1/2/3. Comparing the first AO hand
  per deal after dropping only the deal label gives 290/292/290 different payloads out of 300. Sources:
  D and C/shop_baseline/shop13c_sK+ov2+shopLH2AO/runs.csv:1-301 and ...+shopAO/hands.csv:1 onward.
  The runner uses offset+k and caches by full seed (scripts/rust_shop_panel.py:257-298), then resets with that seed
  (scripts/rust_scripted_shop.py:1066; scripts/native_env.py:88-91). Evidence supports distinct fresh deal blocks;
  confirmation remains conditional on the same three networks, not independent training-copy replication.
- Recording preserved earlier rows: against pre-panel commit 08adcb1, only the three shared CSVs were modified under D;
  all other changes there add new LH2AO files. Removing only the new agents' rows restores byte-identical SHA256s
  for all three CSVs (histogram agent labels include ' greedy'). Existing AO folders were untouched. This matches
  scripts/shop17_check.py:502-508,536-543 and R/{out,out_confirm}/record.txt:1; confirmation is stored separately.
- Loophole review is adequate for this unchanged LH v2: independently scanned all six lh_decisions.csv streams;
  minimum ante 5, only action types 0/1 on both sides, no face-down decisions. Flat steps/blind, no masked actions,
  dead ends or truncations support clean play (R/out/readout.txt:35-41,53-59; R/out_confirm/readout.txt:34-40,52-58).
  Hidden-order protection is supported by code, not zero face-down counts alone: public deck sorting/scrubbing,
  hidden-gate step-asides and fixed preview RNG (scripts/lookahead_hand_rule.py:223-278,352-390), plus live-state
  isolation/mask assertions (scripts/rust_scripted_shop.py:1132-1146). R/loophole_review.md:6-16 correctly reuses
  the prior audit (notes/decisions/rust_port/shop11/results/loophole_review.md:9-13).
- Wording is appropriately limited: panel exploratory, fixed-copy deal uncertainty, confirmation separate
  (R/out/readout.txt:3; R/out_confirm/readout.txt:3); scripted test-time hand player, not improved network
  (R/loophole_review.md:16). Wins are descriptive: panel 13 vs 8, confirmation 23 vs 16, each out of 900;
  these counts do not establish a win-rate improvement. AM1's 0.129 was a forecast, not the measured half-width (P:89-95).

## Should-fix (nonblocking)

1. Append the confirmation's clean human review to R/loophole_review.md, whose current scope is explicitly panel-only
   (:1-4). Confirmation evidence is adequate, but its clean decision is split between the campaign log
   (notes/decisions/jackdaw_rust_upgrade_campaign.tsv:661), R/out_confirm/readout.txt:34-58 and decide_final.txt:3.
2. Preserve the trajectory-level independence checks above in the result write-up. Different file hashes and decision
   totals alone (campaign.tsv:661) are weaker evidence: relabelled copies could also change hashes.

## Next-pass view

Eligibility authorizes planning the stronger teacher pass, not an expected student gain of +0.38. Shop12 improved
held-out agreement to 0.6021-0.6465 yet read +0.097 +/- 0.310 (shop12/results/readout.txt:4-19, under rust_port).
Freeze an honest stronger-teacher comparison first; separate training-label deals, held-out imitation checks and the
roughly 1,000 genuinely unseen evaluation deals, reserving shop17's now-seen confirmation block from that claim.
Compare students against matched plain continuations from the same finals, budget and training deal streams, using
multiple training copies and identical test-time AO. Agreement is a manipulation check; measured game progress is the
outcome. Inspect imitation on consequential late-game choices and student-visited states, not agreement alone.
At unchanged variance, 1,000 deals forecasts about +/-0.170 from shop12's +/-0.310: it still cannot reliably resolve
an effect near +0.097. Predeclare the meaningful effect and decision rule; neither stronger search nor more deals
guarantees transfer. Preserve hidden-state/seed protections, separate fixed-copy from training-copy uncertainty,
and keep wins descriptive unless the next plan explicitly powers and freezes a win-rate comparison (P:40-42;
notes/decisions/owner_questions.md:738).
